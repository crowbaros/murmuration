import os
import time

import unreal as u


def open_shot(name):
    screen = u.LevelSequenceEditorBlueprintLibrary
    level = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    if not level or not level.get_path_name().startswith("/Game/Vigil/TheShore."):
        raise RuntimeError("Open Vigil/TheShore before opening the shot")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    (watch,) = [
        a for a in actors.get_all_level_actors() if a.get_actor_label() == "Watch"
    ]
    take = u.EditorAssetLibrary.load_asset("/Game/Vigil/Shots/" + name)
    if not take or not screen.open_level_sequence(take):
        raise RuntimeError("Open Vigil/Shots/" + name + " in Sequencer")
    screen.pause()
    screen.set_lock_camera_cut_to_viewport(True)
    point = u.MovieSceneSequencePlaybackParams()
    point.frame = u.FrameTime(u.FrameNumber(339))
    screen.set_local_position(point)
    screen.force_update()
    lens = watch.get_cine_camera_component()
    lens.set_editor_property(
        "constrain_aspect_ratio", True, u.PropertyAccessChangeNotifyMode.NEVER
    )
    editor = u.get_editor_subsystem(u.LevelEditorSubsystem)
    editor.set_exact_camera_view(True)
    editor.editor_set_game_view(True)
    editor.editor_invalidate_viewports()
    if (
        screen.get_local_position().frame.frame_number.value != 339
        or not editor.editor_get_game_view()
    ):
        raise RuntimeError("Check the camera at 339")
    u.log("The Fjord opened " + name + " at 339")


def launch():
    name = os.environ.get("FJORD_LENS", "Approach")
    if name not in {"Approach", "Shore", "Close"}:
        raise ValueError("Invalid camera")
    deadline = time.monotonic() + 1.5
    ticks = 0

    def start(delta):
        nonlocal ticks
        ticks += 1
        if ticks < 4 or time.monotonic() < deadline:
            return
        u.unregister_slate_post_tick_callback(handle)
        open_shot(name)

    handle = u.register_slate_post_tick_callback(start)


launch()
