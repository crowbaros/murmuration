#!/usr/bin/env python3
import json
import os
from pathlib import Path
import sys
import time

if '--spectacle-times' in sys.argv:
    assert sys.argv[1] == 'scene' and '--moment' in sys.argv
    assert '--state' not in sys.argv and '--mark' not in sys.argv and '--audio' not in sys.argv
    assert float(sys.argv[sys.argv.index('--moment') + 1]) == 165900
    fault = os.getenv("MOMENTS_FAULT")
    if fault in ("stall", "cancel"):
        time.sleep(12)
    if fault == "long":
        print(" " * 4097, flush=True)
        time.sleep(12)
    moments = [
        ("passage","0:56:29"), ("plume","4:03:14"), ("still","7:36:27"),
        ("great","11:22:12"), ("last","13:36:10"), ("inversion","19:14:14")
    ]
    skip = {"last"} if "--locked" in sys.argv else set()
    if "--exclude" in sys.argv:
        skip.update(sys.argv[sys.argv.index('--exclude') + 1].split(","))
    times = [dict(name=name,mark=mark) for name,mark in moments if name not in skip]
    reply = json.dumps(dict(fps=60 if fault=='invalid' else 30,moments=[] if fault=='empty' else times))
    print(reply[:15], end="", flush=True)
    time.sleep(0.04)
    print(reply[15:])
    sys.exit(int(fault == "exit"))
if sys.argv[1] == '--forecast':
    assert len(sys.argv) == 3
    seed = int(sys.argv[2])
    fault = os.environ.get("FORECAST_FAULT")
    if fault == "stall":
        time.sleep(12)
    dry = dict.fromkeys(("rain","wetness","cover","fog","wind","heading"), 0)
    minutes = [dry] * 721
    if seed == 32:
        minutes = [dict(dry, cover=abs(350-m)*100) for m in range(721)]
    else:
        minutes[150] = dict(dry, rain=65000, wetness=59000)
        minutes[240] = dict(dry, wetness=30284)
    print(json.dumps(dict(seed=-1 if fault else seed, minutes=minutes)))
    sys.exit(0)
if sys.argv[1] == '--list-screens':
    assert len(sys.argv) == 2
    if os.environ.get("SCREEN_QUERY") == "stall":
        time.sleep(12)
    if os.environ.get("SCREEN_QUERY") == "sizes":
        print('[{"connector":"HEADLESS-1","pixels":[1920,1080]},{"connector":"HEADLESS-2","pixels":[1440,900]}]')
    else:
        print("unavailable")
    sys.exit(0)
if sys.argv[1] == 'watch':
    assert '--stats' not in sys.argv and '--ready' in sys.argv
    if '--idle' in sys.argv:
        assert not set(sys.argv) & {'--paused', '--audio', '--snapshot', '--desktop-v1'}
        assert sys.argv[sys.argv.index('--stop-after') + 1] == '15'
    else:
        assert '--snapshot' in sys.argv
if '--audio' in sys.argv:
    assert sys.argv[1] == 'watch' and sys.argv[sys.argv.index('--mix') + 1] == '30,30,100'
    print("Environmental aud", file=sys.stderr, end="", flush=True)
    time.sleep(0.04)
    print("io unavailable. Continuing silently.", file=sys.stderr, flush=True)
    print("frame=10\n" * 300, file=sys.stderr, flush=True)
else:
    assert '--mix' not in sys.argv
if '--sky' in sys.argv and sys.argv[sys.argv.index('--sky') + 1] == 'local':
    assert json.loads(sys.stdin.buffer.read(129)) == [62, -6]
    assert '62.0' not in sys.argv and '-6.0' not in sys.argv
if sys.argv[1] == 'still':
    target = Path(sys.argv[sys.argv.index('--output') + 1])
    size = sys.argv[sys.argv.index('--size') + 1]
    reference = Path.home() / (size + '.png')
    if os.getenv("RETAKE"):
        assert "--hold-shot" in sys.argv
        at = float(sys.argv[sys.argv.index("--at") + 1])
        while True:
            assert not target.exists()
            target.write_bytes(reference.read_bytes())
            if not os.getenv("CAMERA_ONLY"):
                if not os.getenv("FORWARD_ONLY"):
                    print("shot-rewind", file=sys.stderr, flush=True)
                print("shot-forward", file=sys.stderr, flush=True)
            print("shot-", end="", file=sys.stderr, flush=True)
            time.sleep(0.04)
            print("ready", file=sys.stderr, flush=True)
            line = sys.stdin.buffer.readline()
            if not line:
                sys.exit(0)
            view = json.loads(line)
            assert set(view) <= {"size","locked","framing","output","advance_to","rewind_to"}
            if "rewind_to" in view:
                assert not os.getenv("CAMERA_ONLY") and not os.getenv("FORWARD_ONLY")
                assert "advance_to" not in view
                label = view["rewind_to"]
                assert label in ("0:02:02", "0:00")
                new_at = 62 / 30 if label == "0:02:02" else 0
                assert new_at < at
                at = new_at
            if "advance_to" in view:
                assert not os.getenv("CAMERA_ONLY")
                label = view["advance_to"]
                assert label in ("0:02:02", "0:02.3")
                new_at = 62 / 30 if label == "0:02:02" else 2.3
                assert new_at > at
                at = new_at
            target = Path(view["output"])
            size = view["size"]
            name = "portrait" if size == "1080x1920" else size
            reference = Path.home() / (name + ".png")
    if result := os.environ.get("EXPORT_PREVIEW"):
        assert size == "1080x1920" and "--from-launch" in sys.argv
        assert sys.argv[sys.argv.index("--at") + 1] == "1.5"
        if result == "stall":
            time.sleep(30)
        name = "sample.png" if result == "wrong" else "portrait.png"
        target.write_bytes((Path.home() / name).read_bytes())
    elif reference.exists():
        assert '--locked' in sys.argv and '--framing' not in sys.argv and '--state' not in sys.argv
        result = os.getenv('PREVIEW_RESULT')
        if result == 'stall':
            time.sleep(30)
        target.write_bytes(b'invalid' if result == 'bad' else reference.read_bytes())
    else:
        target.write_bytes(b'new')
elif sys.argv[1] == 'record':
    movie = Path(sys.argv[sys.argv.index('--mp4') + 1])
    mode = os.environ['CLIP_RESULT']
    movie.write_bytes(b'' if mode == 'empty' else b'movie')
    total = int(sys.argv[sys.argv.index('--frames') + 1])
    print('lead=30 total=60\nrecor', file=sys.stderr, end='', flush=True)
    if mode in ('cancel', 'save'):
        for _ in range(500):
            if Path.home().joinpath('continue').exists():
                break
            time.sleep(0.01)
    print(f'ded=7 total={total}', file=sys.stderr, flush=True)
    if mode == 'fail':
        sys.exit("Missing video encoder")
    if mode == 'cancel':
        time.sleep(10)
    print(f'recorded={total} total={total}', file=sys.stderr, flush=True)
elif sys.argv[1] == 'watch' and os.getenv('RETURN_PICTURE'):
    assert '--snapshot' in sys.argv and '--output' not in sys.argv
    print("ready", file=sys.stderr, flush=True)
    image = Path.home().joinpath("sample.png").read_bytes()
    mode = os.environ['RETURN_PICTURE']
    if mode == 'crash':
        sys.stdout.buffer.write(image)
        sys.exit(1)
    if mode in ('marked', 'missing-mark', 'bad-mark', 'bad-header', 'no-hold', 'bad-retake', 'in-flight'):
        flock = int(sys.argv[sys.argv.index('--flock') + 1])
        assert '--snapshot-mark' in sys.argv and ('--hold-shot' in sys.argv) == bool(flock)
        if mode == 'in-flight':
            assert '--from-launch' not in sys.argv and '--paused' not in sys.argv
            assert sys.argv[sys.argv.index('--weather-minute') + 1] == "240"
        else:
            assert '--from-launch' in sys.argv and '--paused' in sys.argv
            assert sys.argv[sys.argv.index('--weather-minute') + 1] == "150"
        sys.stdout.buffer.write(b'bad' if mode == 'bad-header' else image)
        sys.stdout.buffer.flush()
        if mode != 'missing-mark':
            print('snap', file=sys.stderr, end="", flush=True)
            time.sleep(0.04)
            stamp = {"mark":"0:09:02","fixed":True,"framing":[125,60,50],"speed":25,"dim":True}
            if mode == 'in-flight':
                stamp = {"mark":"0:00:08","fixed":False,"framing":None,"speed":37,"dim":False}
            print('shot=' + ('?' if mode == 'bad-mark' else json.dumps(stamp)), file=sys.stderr)
        if mode == 'no-hold' or not flock:
            sys.exit(0)
        print("shot-forward\nshot-re", end="", file=sys.stderr, flush=True)
        time.sleep(0.04)
        print("ady", file=sys.stderr, flush=True)
        if mode == 'bad-retake':
            assert json.loads(sys.stdin.readline())["framing"] == [125,60,50]
            sys.exit("Could not load the pack")
        assert not sys.stdin.buffer.read(1)
        sys.exit(0)
    sys.stdout.buffer.write({'valid': image, 'truncated': image[:24], 'bad': b'broken'}[mode])
elif '--paused' in sys.argv and '--from-launch' in sys.argv:
    print("lead=0 total=72000\nlea", file=sys.stderr, end="", flush=True)
    time.sleep(0.04)
    print("d=720 total=72000", file=sys.stderr, flush=True)
    time.sleep(12)
elif '--paused' in sys.argv:
    print("initializing", file=sys.stderr, flush=True)
    time.sleep(4)
else:
    print("not ready\nrea", file=sys.stderr, end="", flush=True)
    time.sleep(0.04)
    print("dy", file=sys.stderr, flush=True)
time.sleep(0.3)
