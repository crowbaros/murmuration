extends SceneTree

var observer := FjordFlight.new()
var player: AnimationPlayer
var lens: Camera3D
var rig: Skeleton3D
var lid: ShaderMaterial
var sea: ShaderMaterial
var head: int
var start := -1
var remaining := 48
var settle: float
var title: String
var destination: String
var readings: Array = []

func _initialize() -> void:
    begin.call_deferred()

func begin() -> void:
    var args := OS.get_cmdline_user_args()
    var job: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(args[0]))
    title = job.camera
    destination = job.output
    settle = job.settle
    Engine.max_fps = int(job.cap)
    var scene: Node3D = load("res://Lookout.tscn").instantiate()
    root.add_child(scene)
    lens = scene.get_node("Lens")
    player = scene.get_node("Takes")
    rig = scene.get_node("Witness/Armature/Skeleton3D")
    head = rig.find_bone("Gaze")
    lid = rig.get_node("Roost").get_surface_override_material(3)
    sea = scene.get_node("Firth/Firth").get_surface_override_material(0)
    player.play(title)
    player.pause()
    player.seek(0.0, true)

func _process(_delta: float) -> bool:
    if not player:
        return false
    if remaining > 0:
        remaining -= 1
        return false
    if start < 0:
        var texture := RenderingServer.texture_get_rd_texture(root.get_texture().get_rid())
        var format := RenderingServer.get_rendering_device().texture_get_format(texture)
        if not format:
            push_error("Missing the Vulkan camera texture")
            quit(1)
            return true
        print("Window %dx%d · Vulkan %dx%d" % [root.size.x, root.size.y, format.width, format.height])
        if root.size != Vector2i(format.width, format.height):
            push_error("The window and camera texture differ in size")
            quit(1)
            return true
        if not observer.observe_window(destination.path_join("timing")):
            quit(1)
            return true
    var tick := Time.get_ticks_usec()
    if start < 0:
        start = tick
    var elapsed := (tick - start) / 1000000.0 - settle
    var duration := player.current_animation_length
    if elapsed > duration + 0.65:
        if not observer.finish_window():
            quit(1)
            return true
        var file := FileAccess.open(destination.path_join("gesture.json"), FileAccess.WRITE)
        file.store_string(JSON.stringify(readings, "", false, true))
        file.close()
        print(title, " complete · ", readings.size())
        quit()
        return true
    player.seek(clampf(elapsed, 0.0, duration), true)
    var angle := rig.get_bone_pose_rotation(head)
    var p := lens.position
    readings.append([elapsed, angle.x, angle.y, angle.z, angle.w,
        lid.get_shader_parameter("membrane"), sea.get_shader_parameter("seconds"),
        lens.fov, lens.attributes.dof_blur_far_distance, p.x, p.y, p.z])
    if not observer.mark_camera(elapsed, root.size):
        quit(1)
        return true
    return false
