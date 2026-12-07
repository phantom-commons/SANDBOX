extends SceneTree
## Headless smoke test for the menu system (main menu panels, pause menu,
## Construct room, seed generator, character profile and settings).
## Run: godot --headless --path <project> --script res://tests/smoke_menus.gd

var failures := 0


func check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		failures += 1


func frames(n: int) -> void:
	for i in n:
		await physics_frame


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	# Point the character profile at a throwaway file before anything
	# (player, menus) can load the real one.
	OS.set_environment("SANDBOX_CHARACTER_PATH", "user://character_smoke.json")
	_test_seed_generator()
	_test_settings_roundtrip()
	_test_character_profile()
	_test_catalogs_and_bounds()
	await _test_main_menu()
	await _test_pause_menu()
	await _test_construct()
	OS.set_environment("SANDBOX_CHARACTER_PATH", "")
	print("MENU SMOKE ", "OK" if failures == 0 else "FAILED (%d)" % failures)
	quit(failures)


func _test_seed_generator() -> void:
	var a := SeedGenerator.seed_from_text("Night Forest")
	var b := SeedGenerator.seed_from_text("night forest")
	check(a == b, "seed_from_text is case-insensitive and deterministic (%s)" % a)
	check(SeedGenerator.is_seed_hex(a), "seed_from_text returns hex")
	check(not SeedGenerator.is_seed_hex("not-a-seed!"), "is_seed_hex rejects text")
	check(SeedGenerator.seed_from_text("0000000000000539") == "0000000000000539", "hex seed passes through")
	var points_a: Array = SeedGenerator.scatter_positions(a, 12, 3.0, 7.0, 1.4)
	var points_b: Array = SeedGenerator.scatter_positions(a, 12, 3.0, 7.0, 1.4)
	check(points_a.size() == 12, "scatter_positions returns 12 points")
	check(points_a.size() == points_b.size() and points_a[0] == points_b[0], "scatter is deterministic")
	var pillars: Array = SeedGenerator.generate_pillars(a)
	check(pillars.size() >= 5 and pillars.size() <= 8, "generate_pillars within 5..8 (%d)" % pillars.size())


func _test_settings_roundtrip() -> void:
	MenuSettings.load_settings()
	var original := {
		"mouse_sensitivity": MenuSettings.mouse_sensitivity,
		"invert_y": MenuSettings.invert_y,
		"master_volume": MenuSettings.master_volume,
		"music_volume": MenuSettings.music_volume,
		"sfx_volume": MenuSettings.sfx_volume,
		"fullscreen": MenuSettings.fullscreen,
		"vsync": MenuSettings.vsync,
		"world_seed": MenuSettings.world_seed,
		"godmode": MenuSettings.godmode,
		"time_scale": MenuSettings.time_scale,
	}

	MenuSettings.mouse_sensitivity = 0.0042
	MenuSettings.invert_y = true
	MenuSettings.master_volume = 0.55
	MenuSettings.music_volume = 0.44
	MenuSettings.sfx_volume = 0.66
	MenuSettings.fullscreen = true
	MenuSettings.vsync = false
	MenuSettings.world_seed = "smoke-seed"
	MenuSettings.godmode = true
	MenuSettings.time_scale = 0.5
	MenuSettings.save_settings()

	MenuSettings.mouse_sensitivity = 0.0022
	MenuSettings.invert_y = false
	MenuSettings.master_volume = 0.8
	MenuSettings.music_volume = 0.8
	MenuSettings.sfx_volume = 0.8
	MenuSettings.fullscreen = false
	MenuSettings.vsync = true
	MenuSettings.world_seed = MenuSettings.DEFAULT_SEED
	MenuSettings.godmode = false
	MenuSettings.time_scale = 1.0
	MenuSettings.load_settings()

	check(is_equal_approx(MenuSettings.mouse_sensitivity, 0.0042), "settings roundtrip sensitivity")
	check(MenuSettings.invert_y, "settings roundtrip invert_y")
	check(is_equal_approx(MenuSettings.master_volume, 0.55), "settings roundtrip master volume")
	check(is_equal_approx(MenuSettings.music_volume, 0.44), "settings roundtrip music volume")
	check(is_equal_approx(MenuSettings.sfx_volume, 0.66), "settings roundtrip sfx volume")
	check(MenuSettings.fullscreen and not MenuSettings.vsync, "settings roundtrip video flags")
	check(MenuSettings.world_seed == "smoke-seed", "settings roundtrip world seed")
	check(MenuSettings.godmode, "settings roundtrip godmode")
	check(is_equal_approx(MenuSettings.time_scale, 0.5), "settings roundtrip time scale")
	check(MenuSettings.island_seed_value() == SeedGenerator.seed_to_int("smoke-seed"), "island_seed_value hashes non-default seeds")

	# Restore whatever the player had before this test ran.
	MenuSettings.mouse_sensitivity = original["mouse_sensitivity"]
	MenuSettings.invert_y = original["invert_y"]
	MenuSettings.master_volume = original["master_volume"]
	MenuSettings.music_volume = original["music_volume"]
	MenuSettings.sfx_volume = original["sfx_volume"]
	MenuSettings.fullscreen = original["fullscreen"]
	MenuSettings.vsync = original["vsync"]
	MenuSettings.world_seed = original["world_seed"]
	MenuSettings.godmode = original["godmode"]
	MenuSettings.time_scale = original["time_scale"]
	MenuSettings.save_settings()


func _test_character_profile() -> void:
	var profile := CharacterProfile.load_or_create()
	profile.display_name = "Smoke Wanderer"
	profile.accent_color = Color(1.0, 0.60, 0.72)
	profile.lantern_color = Color(0.42, 0.90, 1.0)
	profile.fov = 88.0
	profile.sensitivity_multiplier = 1.4
	profile.speed_multiplier = 1.25
	profile.save()

	var reloaded := CharacterProfile.load_or_create()
	check(reloaded.display_name == "Smoke Wanderer", "character profile name roundtrip")
	check(is_equal_approx(reloaded.fov, 88.0), "character profile fov roundtrip")
	check(is_equal_approx(reloaded.sensitivity_multiplier, 1.4), "character profile sensitivity roundtrip")
	check(is_equal_approx(reloaded.speed_multiplier, 1.25), "character profile speed roundtrip")
	check(absf(reloaded.accent_color.r - 1.0) < 0.01 and absf(reloaded.accent_color.g - 0.60) < 0.01 and absf(reloaded.accent_color.b - 0.72) < 0.01, "character profile accent roundtrip")
	check(absf(reloaded.lantern_color.r - 0.42) < 0.01 and absf(reloaded.lantern_color.g - 0.90) < 0.01 and absf(reloaded.lantern_color.b - 1.0) < 0.01, "character profile lantern roundtrip")


func _test_catalogs_and_bounds() -> void:
	var scenes: Array = SceneCatalog.list_scenes()
	var paths: Array[String] = []
	for entry in scenes:
		paths.append(str(entry["path"]))
	check(paths.has("res://scenes/main_menu.tscn"), "catalog finds main_menu.tscn")
	check(paths.has("res://scenes/main.tscn"), "catalog finds main.tscn")
	check(paths.has("res://scenes/construct.tscn"), "catalog finds construct.tscn")
	check(paths.has("res://scenes/vagon/vagon_interior.tscn"), "catalog finds vagon_interior.tscn")
	check(SceneCatalog.classify_scene("res://scenes/vagon/vagon_interior.tscn") == "level", "vagon classified as level")

	var models: Array = SceneCatalog.list_models()
	check(models.size() >= 18, "catalog finds at least 18 models (%d)" % models.size())
	var bounds := ModelGallery.bounds_for_path("res://assets/models/mannequin_175.glb")
	check(bounds.size.y > 1.0, "mannequin bounds are human-sized (height %.2f)" % bounds.size.y)
	var missing := ModelGallery.bounds_for_path("res://assets/models/does_not_exist.glb")
	check(missing.size.length() < 0.001, "missing model bounds are empty, not an error")


func _test_main_menu() -> void:
	var packed := load("res://scenes/main_menu.tscn") as PackedScene
	check(packed != null, "main_menu.tscn loads")
	if packed == null:
		return
	var menu = packed.instantiate()
	root.add_child(menu)
	await frames(3)

	var buttons: Array[Node] = []
	_collect_buttons(menu, buttons)
	check(buttons.size() >= 10, "main menu builds at least 10 buttons (%d)" % buttons.size())

	for panel_name in ["LevelPanel", "SeedPanel", "CharacterPanel", "OptionsPanel", "DevPanel"]:
		var panel = menu.get_node_or_null(panel_name)
		check(panel != null and not panel.visible, "%s exists and starts hidden" % panel_name)

	menu.call("_on_options_pressed")
	check(menu.get_node("OptionsPanel").visible, "options panel opens")
	menu.call("_on_back_pressed")
	check(menu.get_node("MainMenu").visible, "back returns to main box")

	menu.call("_on_levels_pressed")
	check(menu.get_node("LevelPanel").visible, "level selector opens")
	menu.call("_on_back_pressed")

	menu.call("_on_seed_pressed")
	check(menu.get_node("SeedPanel").visible, "seed panel opens")
	menu.call("_on_back_pressed")

	menu.call("_on_character_pressed")
	check(menu.get_node("CharacterPanel").visible, "character panel opens")
	menu.call("_on_back_pressed")

	menu.call("_on_dev_pressed")
	check(menu.get_node("DevPanel").visible, "dev panel opens")
	menu.call("_on_back_pressed")

	menu.free()
	await frames(2)


func _test_pause_menu() -> void:
	var packed := load("res://scenes/pause_menu.tscn") as PackedScene
	check(packed != null, "pause_menu.tscn loads")
	if packed == null:
		return
	var pause = packed.instantiate()
	root.add_child(pause)
	await frames(3)
	check(pause.process_mode == Node.PROCESS_MODE_ALWAYS, "pause menu process mode is ALWAYS")
	check(not pause.call("is_open"), "pause menu starts closed")

	pause.call("open_pause_menu")
	check(paused, "open_pause_menu pauses the tree")
	check(pause.call("is_open"), "pause menu reports open")
	# Close again in the same frame: awaiting physics while paused stalls.
	pause.call("close_pause_menu")
	check(not paused, "close_pause_menu unpauses the tree")
	check(not pause.call("is_open"), "pause menu reports closed after close")

	pause.free()
	await frames(2)


func _test_construct() -> void:
	var packed := load("res://scenes/construct.tscn") as PackedScene
	check(packed != null, "construct.tscn loads")
	if packed == null:
		return
	var construct = packed.instantiate()
	root.add_child(construct)
	await frames(10)

	check(construct.call("spawn_selected_prop", "res://assets/models/TeapotHero60.glb"), "construct pulls in a model")
	check(not construct.call("spawn_selected_prop", "res://assets/models/nope.glb"), "construct rejects a missing model")
	var scattered: int = construct.call("apply_seed_scatter", "smoke-seed")
	check(scattered > 0, "seed scatter spawns props (%d)" % scattered)
	check(construct.get_node_or_null("Player") != null, "construct has a player")

	var player = construct.get_node("Player")
	check(player.get("profile") != null, "player loaded a character profile")
	check(player.get("collision_shape") != null, "player has collision shape ref for godmode noclip")

	var was_godmode: bool = MenuSettings.godmode
	MenuSettings.godmode = true
	await frames(5)
	check(player.collision_shape.disabled, "godmode disables collision (noclip)")
	MenuSettings.godmode = was_godmode
	await frames(5)
	check(not player.collision_shape.disabled, "leaving godmode re-enables collision")

	construct.free()
	await frames(2)


func _collect_buttons(node: Node, result: Array[Node]) -> void:
	if node is Button:
		result.append(node)
	for child in node.get_children():
		_collect_buttons(child, result)
