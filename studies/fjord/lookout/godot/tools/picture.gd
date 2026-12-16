extends SceneTree

func _initialize() -> void:
    capture.call_deferred()

func stream(directory: String, index: int, picture: Image) -> bool:
    var deadline := Time.get_ticks_msec() + 60000
    var previous := directory.path_join("%04d.rgba" % (index - 4))
    while index >= 4 and FileAccess.file_exists(previous):
        if Time.get_ticks_msec() >= deadline:
            return false
        OS.delay_msec(4)
    var path := directory.path_join("%04d.rgba" % index)
    var partial := path + ".partial"
    var file := FileAccess.open(partial, FileAccess.WRITE)
    if not file:
        return false
    picture.convert(Image.FORMAT_RGBA8)
    var written := file.store_buffer(picture.get_data())
    file.close()
    return written and DirAccess.rename_absolute(partial, path) == OK

func capture() -> void:
    var arguments := OS.get_cmdline_user_args()
    var job: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(arguments[0]))
    var scene: Node3D = load("res://Lookout.tscn").instantiate()
    root.add_child(scene)
    var player: AnimationPlayer = scene.get_node("Takes")
    var size := Vector2i(int(job.width), int(job.height))
    for i in 8:
        await RenderingServer.frame_post_draw
    for shot in job.cameras:
        player.play(shot)
        player.pause()
        var count := 0
        for index in job.steps:
            player.seek(int(index) / 60.0, true)
            for i in (int(job.settle) if count > 0 else 5):
                await RenderingServer.frame_post_draw
            var picture := root.get_texture().get_image()
            if not picture or picture.get_size() != size:
                push_error("Check the camera gate and output size")
                quit(1)
                return
            if index in job.stills:
                picture.convert(Image.FORMAT_RGB8)
                var path := "%s/%s-%03d.png" % [job.destination, shot, int(index)]
                if picture.save_png(path) != OK:
                    push_error("Could not save the still")
                    quit(1)
                    return
            if job.has("scratch") and not stream(job.scratch, count, picture):
                push_error("Could not write the film")
                quit(1)
                return
            count += 1
            if count % 60 == 0:
                print(shot, " · ", count)
        print(shot, " complete · ", count)
    quit()
