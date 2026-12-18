extends Node3D

const CAMERAS = ["Approach", "Shore", "Close"]
const LAST = 719
const FPS = 60.0

@onready var takes: AnimationPlayer = $Takes

func _ready() -> void:
    takes.animation_finished.connect(finish)
    frame(0, true)

func finish(_camera: StringName) -> void:
    frame(LAST)

func frame(number: int, run := false, camera := "") -> void:
    var title := camera if not camera.is_empty() else String(takes.assigned_animation)
    takes.play(title if not title.is_empty() else CAMERAS[0])
    takes.seek(clampi(number, 0, LAST) / FPS, true)
    if not run:
        takes.pause()

func _unhandled_key_input(event: InputEvent) -> void:
    if not event is InputEventKey or not event.pressed or event.echo:
        return
    var at := clampi(roundi(takes.current_animation_position * FPS), 0, LAST)
    match event.keycode:
        KEY_ESCAPE:
            get_tree().quit()
        KEY_1, KEY_2, KEY_3:
            frame(at, takes.is_playing(), CAMERAS[event.keycode - KEY_1])
        KEY_SPACE:
            if takes.is_playing():
                frame(at)
            else:
                frame(0 if at == LAST else at, true)
        KEY_LEFT, KEY_RIGHT:
            frame(at + (1 if event.keycode == KEY_RIGHT else -1))
        KEY_HOME, KEY_END:
            frame(0 if event.keycode == KEY_HOME else LAST)
        KEY_PAGEUP, KEY_PAGEDOWN:
            var direction := 1 if event.keycode == KEY_PAGEDOWN else -1
            var target := LAST if direction > 0 else 0
            var take := takes.get_animation(takes.assigned_animation)
            for mark in take.get_marker_names():
                var index := roundi(take.get_marker_time(mark) * FPS)
                if direction * (index - at) > 0 and direction * (target - index) > 0:
                    target = index
            frame(target)
        KEY_R:
            frame(0, true)
