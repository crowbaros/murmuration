extends SceneTree

func _initialize() -> void:
    inspect.call_deferred()

func xyz(point: Vector3) -> Array:
    return [point.x, point.y, point.z]

func pose(rig: Skeleton3D) -> Dictionary:
    var result := {}
    for index in rig.get_bone_count():
        var rotation := rig.get_bone_pose_rotation(index)
        result[rig.get_bone_name(index)] = [
            xyz(rig.get_bone_pose_position(index)),
            [rotation.x, rotation.y, rotation.z, rotation.w],
        ]
    return result

func transport(player: AnimationPlayer) -> bool:
    for action in [
        [KEY_HOME, "Approach", 0, false],
        [KEY_PAGEDOWN, "Approach", 99, false],
        [KEY_PAGEDOWN, "Approach", 190, false],
        [KEY_3, "Close", 190, false],
        [KEY_PAGEDOWN, "Close", 339, false],
        [KEY_2, "Shore", 339, false],
        [KEY_PAGEDOWN, "Shore", 559, false],
        [KEY_PAGEDOWN, "Shore", 700, false],
        [KEY_END, "Shore", 719, false],
        [KEY_3, "Close", 719, false],
        [KEY_RIGHT, "Close", 719, false],
        [KEY_LEFT, "Close", 718, false],
        [KEY_SPACE, "Close", 718, true],
        [KEY_NONE, "Close", 719, false],
        [KEY_1, "Approach", 719, false],
        [KEY_SPACE, "Approach", 0, true],
        [KEY_END, "Approach", 719, false],
        [KEY_PAGEUP, "Approach", 700, false],
        [KEY_R, "Approach", 0, true],
    ]:
        if action[0] == KEY_NONE:
            player.advance(1.0)
        else:
            var event := InputEventKey.new()
            event.pressed = true
            event.keycode = action[0]
            root.push_input(event)
        if player.assigned_animation != action[1] or player.is_playing() != action[3]:
            return false
        if roundi(60 * player.current_animation_position) != action[2]:
            return false
    return true

func inspect() -> void:
    var scene: Node3D = load("res://Lookout.tscn").instantiate()
    root.add_child(scene)
    var camera: Camera3D = scene.get_node("Lens")
    var player: AnimationPlayer = scene.get_node("Takes")
    var rig: Skeleton3D = scene.get_node("Witness/Armature/Skeleton3D")
    var iris: ShaderMaterial = rig.get_node("Roost").get_surface_override_material(3)
    var sea: ShaderMaterial = scene.get_node("Firth/Firth").get_surface_override_material(0)
    var sky: ShaderMaterial = scene.get_node("Horizon/Horizon").get_surface_override_material(0)
    if not transport(player):
        push_error("The review keys did not hold the selected pose")
        quit(1)
        return
    var frames := {}
    for shot in player.get_animation_list():
        var take := player.get_animation(shot)
        for track in take.get_track_count():
            if take.track_is_imported(track):
                push_error("Take %s has an imported track at %s" % [shot, take.track_get_path(track)])
                quit(1)
                return
        player.play(shot)
        player.pause()
        var samples := []
        var marks := {}
        for name in take.get_marker_names():
            marks[name] = take.get_marker_time(name)
        for index in range(721) + [559, 99, 700, 190, 339]:
            player.seek(index / 60.0, true)
            samples.append([
                index, xyz(camera.position), xyz(-camera.transform.basis.z), camera.fov,
                camera.attributes.dof_blur_far_distance, camera.attributes.dof_blur_near_distance,
                iris.get_shader_parameter("membrane"), sea.get_shader_parameter("seconds"),
                sky.get_shader_parameter("seconds"), pose(rig),
            ])
        frames[shot] = {"duration":take.length, "rate":take.step, "marks":marks, "samples":samples}
    var record := FileAccess.open(OS.get_cmdline_user_args()[0], FileAccess.WRITE)
    record.store_string(JSON.stringify(frames, "", true, true))
    record.close()
    print("Evaluated ", frames.size(), " camera moves")
    quit()
