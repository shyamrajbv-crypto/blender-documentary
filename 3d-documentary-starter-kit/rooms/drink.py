bpy.data.objects["chair"].scale.z *= 1.028
people.play("drink", (1.6, 2.14), "S")
aim = (1.55, 2.04, 1.115)
cam = look.camera((.45, 1, 1.31), aim, 65, 8)
cam.data.dof.focus_distance = 1.36
look.move(cam, ((.45, 1, 1.31), aim), ((.48, 1.2, 1.33), aim), 1, bpy.context.scene.frame_end)
