import argparse
import json
import math
import subprocess
import tempfile
from fractions import Fraction
from pathlib import Path

import moderngl as gl
from scope import Scope, shader

EXPOSURE = """
#version 430
uniform sampler2D source;
uniform float factor;
out vec4 pixel;
void main(){
    vec3 x=texelFetch(source,ivec2(gl_FragCoord.xy),0).rgb;
    if(factor==0.){
        vec3 v=mix(x/12.92,pow((x+.055)/1.055,vec3(2.4)),greaterThan(x,vec3(.04045)));
        pixel=vec4(v,1.);
    } else {
        x*=factor;
        vec3 v=mix(x*12.92,1.055*pow(x,vec3(1./2.4))-.055,greaterThan(x,vec3(.0031308)));
        pixel=vec4(v,1.);
    }
}
"""


def offsets(samples, angle, fps):
    return [((s + 0.5) / samples - 0.5) * angle / (360 * fps) for s in range(samples)]


class Shutter:
    def __init__(self, scope):
        self.scope = scope
        ctx = scope.ctx
        self.light = ctx.texture(scope.size, 4, dtype="f4")
        self.target = ctx.framebuffer([self.light])
        self.program = ctx.program(
            vertex_shader=shader("screen.vert"), fragment_shader=EXPOSURE
        )
        self.program["source"] = 13
        self.va = ctx.vertex_array(self.program, [])

    def begin(self):
        self.target.clear()

    def add(self):
        ctx = self.scope.ctx
        self.target.use()
        ctx.enable(gl.BLEND)
        ctx.blend_func = gl.ONE, gl.ONE
        self.program["factor"] = 0
        self.scope.frame.use(13)
        self.va.render(gl.TRIANGLES, vertices=3)
        ctx.disable(gl.BLEND)

    def finish(self, samples):
        self.scope.resolved.use()
        self.light.use(13)
        self.program["factor"] = 1 / samples
        self.va.render(gl.TRIANGLES, vertices=3)


def encode(a, path):
    filt = (
        "vflip,scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,"
        "format=yuv420p,setsar=1,setparams=range=limited:color_primaries=bt709:color_trc=iec61966-2-1:colorspace=bt709"
    )
    return subprocess.Popen(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-xerror",
            "-filter_threads",
            "4",
            "-f",
            "rawvideo",
            "-s",
            f"{a.width}x{a.height}",
            "-pix_fmt",
            "rgb24",
            "-framerate",
            str(a.fps),
            "-i",
            "pipe:0",
            "-an",
            "-map_metadata",
            "-1",
            "-vf",
            filt,
            "-c:v",
            "libx264",
            "-preset",
            a.preset,
            "-crf",
            str(a.quality),
            "-threads",
            "10",
            "-g",
            str(a.fps * 2),
            "-color_range",
            "tv",
            "-colorspace",
            "bt709",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "iec61966-2-1",
            "-movflags",
            "+faststart",
            "-metadata",
            "title=Murmuration · The Fjord",
            "-n",
            str(path),
        ],
        stdin=subprocess.PIPE,
    )


def capture(a, frames, path):
    times = offsets(a.samples, a.shutter, a.fps)
    options = {
        "locked": a.locked,
        "natural": a.natural,
        "reduced": a.gentle,
        "dim": a.dim,
    }
    rate = 0.48 if a.gentle else 1.0
    scope = Scope(a.width, a.height)
    try:
        shutter = Shutter(scope) if a.samples > 1 else None
        with encode(a, path) as encoder:
            for index in range(frames):
                t = a.at + index / a.fps
                if shutter:
                    shutter.begin()
                for delta in times:
                    shot = scope.fetch(
                        (t + delta) * rate, a.moment, a.view, a.seed, **options
                    )
                    scope.paint(shot)
                    if shutter:
                        shutter.add()
                if shutter:
                    shutter.finish(a.samples)
                encoder.stdin.write(scope.resolved.read(components=3, alignment=1))
                if (index + 1) % (a.fps * 5) == 0 or index + 1 == frames:
                    print(a.file.name, index + 1, "of", frames, flush=True)
        if encoder.returncode:
            raise RuntimeError(f"Encoder exited with {encoder.returncode}")
    finally:
        scope.close()


def check(a, frames, path):
    data = json.loads(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)]
        )
    )
    (video,) = data["streams"]
    if (
        video["codec_name"] != "h264"
        or video["pix_fmt"] != "yuv420p"
        or video.get("sample_aspect_ratio") != "1:1"
        or video.get("color_transfer") != "iec61966-2-1"
        or video.get("color_space") != "bt709"
        or video.get("color_primaries") != "bt709"
        or video.get("color_range") != "tv"
        or (
            video["width"],
            video["height"],
            int(video["nb_frames"]),
            Fraction(video["avg_frame_rate"]),
        )
        != (a.width, a.height, frames, a.fps)
    ):
        raise ValueError("Encoded take differs from request")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("file", type=Path)
    p.add_argument("--width", type=int, default=1920)
    p.add_argument("--height", type=int, default=1080)
    p.add_argument("--view")
    p.add_argument("--moment", type=float, default=691.0)
    p.add_argument("--at", type=float, default=0.0)
    p.add_argument("--seed", type=int, default=9801)
    p.add_argument("--seconds", type=float, default=20.0)
    p.add_argument("--fps", type=int, default=60)
    p.add_argument("--samples", type=int, default=1)
    p.add_argument("--shutter", type=float, default=168.0)
    p.add_argument("--quality", type=int, default=15)
    p.add_argument("--preset", choices=["fast", "medium", "slow"], default="medium")
    p.add_argument("--locked", action="store_true")
    p.add_argument("--natural", action="store_true")
    p.add_argument("--gentle", action="store_true")
    p.add_argument("--dim", action="store_true")
    a = p.parse_args()
    if a.file.suffix.lower() != ".mp4" or a.file.exists():
        p.error("Choose a new MP4 filename")
    if min(a.width, a.height) < 2 or a.width % 2 or a.height % 2:
        p.error("Use positive even dimensions")
    if (
        not all(map(math.isfinite, [a.at, a.moment, a.seconds]))
        or a.fps <= 0
        or a.samples < 1
        or not 0 <= a.shutter <= 360
    ):
        p.error("Check the frame timing and shutter angle")
    frames = round(a.seconds * a.fps)
    if frames < 1 or abs(frames - a.seconds * a.fps) > 1e-6:
        p.error("Choose a whole number of frames")
    a.file.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=a.file.parent) as folder:
        stage = Path(folder) / "take.mp4"
        capture(a, frames, stage)
        check(a, frames, stage)
        a.file.hardlink_to(stage)


if __name__ == "__main__":
    main()
