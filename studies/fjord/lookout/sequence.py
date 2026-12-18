import os
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
from choreography import BLINKS, FPS, MARKS, SECONDS, membrane
from timeline import LENS, SHOTS, TICKS, TRANSFORM, camera, curves

ROOT = "/Game/Vigil"
FOLDER = ROOT + "/Shots"
LENGTH = SECONDS * FPS
LINEAR = u.MovieSceneKeyInterpolation.LINEAR
TOOLS = u.AssetToolsHelpers.get_asset_tools()
ASSETS = u.EditorAssetLibrary


def section(track):
    part = track.add_section()
    part.set_range(0, LENGTH)
    return part


def child(sequence, parent, component):
    binding = sequence.add_possessable(component)
    binding.set_parent(parent)
    return binding


def animate(channel, keys):
    for key in keys:
        point = channel.add_key(
            u.FrameNumber(key.tick),
            key.value,
            0.0,
            u.MovieSceneTimeUnit.TICK_RESOLUTION,
            u.MovieSceneKeyInterpolation.USER,
        )
        point.set_arrive_tangent(key.tangent)
        point.set_leave_tangent(key.tangent)


def bind_camera(sequence, actor, values):
    watch = sequence.add_possessable(actor)
    cut = section(sequence.add_track(u.MovieSceneCameraCutTrack))
    cut.set_camera_binding_id(sequence.get_binding_id(watch))
    transform = section(watch.add_track(u.MovieScene3DTransformTrack))
    channels = transform.get_channels_by_type(u.MovieSceneScriptingDoubleChannel)
    for name, channel in zip(TRANSFORM, channels[:6], strict=True):
        animate(channel, values[name])
    for channel in channels[6:9]:
        channel.set_default(1.0)
    lens = child(sequence, watch, actor.get_cine_camera_component())
    for path in LENS:
        track = lens.add_track(u.MovieSceneFloatTrack)
        track.set_property_name_and_path(path.split(".")[-1], path)
        (channel,) = section(track).get_channels_by_type(
            u.MovieSceneScriptingFloatChannel
        )
        animate(channel, values[path])


def parameter(binding, component, slot, path, keys):
    material = binding.add_track(u.MovieSceneComponentMaterialTrack)
    info = u.ComponentMaterialInfo()
    info.set_editor_property("material_type", u.ComponentMaterialType.INDEXED_MATERIAL)
    info.set_editor_property("material_slot_index", slot)
    info.set_editor_property(
        "material_slot_name", component.get_material_slot_names()[slot]
    )
    material.set_material_info(info)
    curve = section(material)
    field = u.MaterialParameterInfo()
    field.set_editor_property("name", path)
    for key in keys:
        curve.add_scalar_parameter_key(
            field, u.FrameNumber(key.tick), key.value, "", "", LINEAR
        )
    curve.set_range(0, LENGTH)


def compose(name, title, actors):
    path = FOLDER + "/" + title
    if ASSETS.does_asset_exist(path):
        raise FileExistsError(path)
    sequence = TOOLS.create_asset(
        title, FOLDER, u.LevelSequence, u.LevelSequenceFactoryNew()
    )
    sequence.set_tick_resolution_directly(u.FrameRate(TICKS, 1))
    sequence.set_display_rate(u.FrameRate(FPS, 1))
    sequence.set_playback_start(0)
    sequence.set_playback_end(LENGTH)
    sequence.set_view_range_start(0.0)
    sequence.set_view_range_end(float(SECONDS))
    values = curves(name)
    bind_camera(sequence, actors["Watch"], values)
    actor = actors["Perch"]
    mesh = actor.get_component_by_class(u.SkeletalMeshComponent)
    bird = child(sequence, sequence.add_possessable(actor), mesh)
    motion = section(bird.add_track(u.MovieSceneSkeletalAnimationTrack))
    settings = motion.get_editor_property("params")
    settings.set_editor_property("animation", ASSETS.load_asset(ROOT + "/Listen"))
    motion.set_editor_property("params", settings)
    eye = mesh.get_material_index("Eye")
    if eye < 0:
        raise ValueError("Missing eye material")
    parameter(bird, mesh, eye, "Blink", values["Blink"])
    for key in ["Horizon", "Firth"]:
        actor = actors[key]
        comp = actor.static_mesh_component
        water = child(sequence, sequence.add_possessable(actor), comp)
        parameter(water, comp, 0, "Elapsed", values["Elapsed"])
    for frame, label in MARKS.items():
        at = u.FrameNumber(frame)
        sequence.add_marked_frame_range_to_sequence(
            at, at, u.MovieSceneTimeUnit.DISPLAY_RATE, label
        )
    if not ASSETS.save_loaded_asset(sequence, False):
        raise RuntimeError(f"Cannot save {title}")


def check_curve(sequence, channel, expected, tolerance):
    values = channel.evaluate_keys(
        sequence.get_playback_range(), u.FrameRate(FPS * 2, 1)
    )
    if len(values) != len(expected):
        raise ValueError(f"Missing keys on {channel.get_name()} ({len(values)})")
    error = max(abs(v - e) for v, e in zip(values, expected, strict=True))
    if not error <= tolerance:
        raise ValueError(f"Check {channel.get_name()} ({error})")


def check(name, title, actors):
    sequence = ASSETS.load_asset(FOLDER + "/" + title)
    if (
        not sequence
        or sequence.get_playback_start() != 0
        or sequence.get_playback_end() != LENGTH
    ):
        raise ValueError(f"Check the length of {title}")
    for rate, number in (
        (sequence.get_tick_resolution(), TICKS),
        (sequence.get_display_rate(), FPS),
    ):
        if rate.numerator != number or rate.denominator != 1:
            raise ValueError("Wrong time base")
    marks = sequence.get_marked_frames_from_sequence()
    if (
        len(marks) != len(MARKS)
        or any(mark.is_range() for mark in marks)
        or {mark.get_start_frame().value: mark.label for mark in marks} != MARKS
    ):
        raise ValueError("Check the film marks")
    shots = [camera(i * TICKS // (2 * FPS), name) for i in range(2 * LENGTH)]
    expected = dict(zip((*TRANSFORM, *LENS), zip(*shots, strict=True), strict=True))
    paths = set()
    world = actors["Watch"].get_world()
    for binding in sequence.get_bindings():
        (subject,) = sequence.locate_bound_objects(binding, world)
        for track in binding.get_tracks():
            (part,) = track.get_sections()
            if part.get_start_frame() != 0 or part.get_end_frame() != LENGTH:
                raise ValueError("Check the section extent")
            if isinstance(track, u.MovieScene3DTransformTrack):
                if subject != actors["Watch"]:
                    raise ValueError("Unbound camera")
                channels = part.get_channels_by_type(u.MovieSceneScriptingDoubleChannel)
                for path, channel in zip(TRANSFORM, channels[:6], strict=True):
                    check_curve(sequence, channel, expected[path], 0.0011)
                    paths.add(path)
            elif isinstance(track, u.MovieSceneFloatTrack):
                if subject != actors["Watch"].get_cine_camera_component():
                    raise ValueError("Unbound lens")
                path = str(track.get_property_path())
                (channel,) = part.get_channels_by_type(
                    u.MovieSceneScriptingFloatChannel
                )
                check_curve(sequence, channel, expected[path], 0.0011)
                paths.add(path)
            elif isinstance(track, u.MovieSceneSkeletalAnimationTrack):
                action = part.get_editor_property("params").get_editor_property(
                    "animation"
                )
                if action != ASSETS.load_asset(ROOT + "/Listen"):
                    raise ValueError("Missing performance")
                paths.add("Listen")
            elif isinstance(track, u.MovieSceneComponentMaterialTrack):
                (channel,) = part.get_channels_by_type(
                    u.MovieSceneScriptingFloatChannel
                )
                key = subject.get_owner().get_actor_label()
                if key == "Perch":
                    target = [membrane(i / (2 * FPS)) for i in range(2 * LENGTH)]
                else:
                    target = [i / (2 * FPS) for i in range(2 * LENGTH)]
                check_curve(sequence, channel, target, 0.00001)
                paths.add(key)
    (cut,) = sequence.get_tracks()
    (part,) = cut.get_sections()
    if (
        not isinstance(cut, u.MovieSceneCameraCutTrack)
        or part.get_start_frame() != 0
        or part.get_end_frame() != LENGTH
        or list(
            sequence.locate_bound_objects(
                sequence.resolve_binding_id(part.get_camera_binding_id()), world
            )
        )
        != [actors["Watch"]]
    ):
        raise ValueError("Check the camera cut")
    if paths != set(expected) | {"Firth", "Horizon", "Listen", "Perch"}:
        raise ValueError(f"Incomplete tracks in {title} {paths}")


def visit(player, actors, name, frame):
    point = u.MovieSceneSequencePlaybackParams()
    point.frame = u.FrameTime(u.FrameNumber(frame))
    player.set_local_position(point)
    player.force_update()
    if player.get_local_position().frame.frame_number.value != frame:
        raise ValueError("Unexpected playhead")
    view = actors["Watch"]
    lens = view.get_cine_camera_component()
    bird = actors["Perch"].get_component_by_class(u.SkeletalMeshComponent)
    iris = bird.get_material(bird.get_material_index("Eye"))
    location = view.get_actor_location()
    angle = view.get_actor_rotation()
    focus = lens.get_editor_property("focus_settings")
    seen = (
        location.x,
        location.y,
        location.z,
        angle.roll,
        angle.pitch,
        angle.yaw,
        lens.get_editor_property("current_focal_length"),
        focus.get_editor_property("manual_focus_distance"),
        lens.get_editor_property("current_aperture"),
    )
    expected = camera(frame * TICKS // FPS, name)
    for path, value, target in zip((*TRANSFORM, *LENS), seen, expected, strict=True):
        if not abs(value - target) <= 0.0012:
            raise ValueError(f"{path} missed its target on frame {frame}")
    time = frame / FPS
    if not abs(iris.get_scalar_parameter_value("Blink") - membrane(time)) <= 0.00001:
        raise ValueError(f"Check the eyelid on frame {frame}")
    for label in ("Horizon", "Firth"):
        sky = actors[label].static_mesh_component.get_material(0)
        if not abs(sky.get_scalar_parameter_value("Elapsed") - time) <= 0.00001:
            raise ValueError(f"Check {label} on frame {frame}")
    return bird.get_socket_rotation("Gaze").yaw


def scrub(name, title, actors):
    player = u.LevelSequenceEditorBlueprintLibrary
    sequence = ASSETS.load_asset(FOLDER + "/" + title)
    if not sequence or not player.open_level_sequence(sequence):
        raise ValueError(f"Cannot open {title}")
    try:
        player.pause()
        player.set_lock_camera_cut_to_viewport(True)
        frames = {1, LENGTH - 1, *MARKS, *range(0, LENGTH, FPS // 2)}
        for blink in BLINKS:
            center = round(blink * FPS)
            frames.update(range(center - 7, center + 9))
        angles = {}
        for frame in sorted(frames) + [339, 190, 99, 700, 0]:
            angle = visit(player, actors, name, frame)
            if not abs(angles.setdefault(frame, angle) - angle) < 0.01:
                raise ValueError(f"Head turn drifted at {frame} in {title}")
        span = max(angles.values()) - min(angles.values())
        if not 32 <= span < 90:
            raise ValueError(f"Missing head turn in {title}")
        u.log(f"Lookout {title} head turn {span:.4f} degrees")
    finally:
        player.close_level_sequence()


def main():
    action = os.environ["LOOKOUT_SEQUENCE"]
    if action == "scrub":
        world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    else:
        world = u.EditorLoadingAndSavingUtils.load_map(ROOT + "/TheShore")
    if not world or not world.get_path_name().startswith(ROOT + "/TheShore."):
        raise ValueError("Cannot open the shore")
    actors = {
        actor.get_actor_label(): actor
        for actor in u.get_editor_subsystem(
            u.EditorActorSubsystem
        ).get_all_level_actors()
    }
    run = {"create": compose, "check": check, "scrub": scrub}[action]
    for name, title in SHOTS.items():
        run(name, title, actors)
        u.log(f"Lookout {action} {title} complete")


main()
