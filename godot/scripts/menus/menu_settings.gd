class_name MenuSettings
extends Object

## Persistent menu/world settings. Static class (no autoload) so headless
## smoke tests that replace the MainLoop with --script keep working.
## Adapted from Forest_Organized's Settings and COGITO's OptionsConstants
## pattern: ConfigFile at user://, volumes stored linear 0..1 and applied
## as decibels per audio bus (missing buses are skipped silently).

const CONFIG_PATH: String = "user://menu_options.cfg"
const SECTION_CONTROLS: String = "controls"
const SECTION_VIDEO: String = "video"
const SECTION_AUDIO: String = "audio"
const SECTION_WORLD: String = "world"
const SECTION_DEV: String = "dev"

const DEFAULT_SEED: String = "night-forest"
## Island._init default in scripts/island.gd. The default seed phrase maps
## back to this value in world.gd so the shipped island is unchanged until
## the player picks a different seed.
const DEFAULT_ISLAND_SEED: int = 1337

static var mouse_sensitivity: float = 0.0022
static var invert_y: bool = false
static var master_volume: float = 0.8
static var music_volume: float = 0.8
static var sfx_volume: float = 0.8
static var fullscreen: bool = false
static var vsync: bool = true
static var world_seed: String = DEFAULT_SEED
static var godmode: bool = false
static var time_scale: float = 1.0


static func load_settings() -> void:
	var config := ConfigFile.new()
	if config.load(CONFIG_PATH) != OK:
		apply_audio()
		apply_video()
		apply_dev()
		return
	mouse_sensitivity = float(config.get_value(SECTION_CONTROLS, "mouse_sensitivity", mouse_sensitivity))
	invert_y = bool(config.get_value(SECTION_CONTROLS, "invert_y", invert_y))
	master_volume = float(config.get_value(SECTION_AUDIO, "master_volume", master_volume))
	music_volume = float(config.get_value(SECTION_AUDIO, "music_volume", music_volume))
	sfx_volume = float(config.get_value(SECTION_AUDIO, "sfx_volume", sfx_volume))
	fullscreen = bool(config.get_value(SECTION_VIDEO, "fullscreen", fullscreen))
	vsync = bool(config.get_value(SECTION_VIDEO, "vsync", vsync))
	world_seed = str(config.get_value(SECTION_WORLD, "seed", world_seed))
	godmode = bool(config.get_value(SECTION_DEV, "godmode", godmode))
	time_scale = clampf(float(config.get_value(SECTION_DEV, "time_scale", time_scale)), 0.1, 3.0)
	apply_audio()
	apply_video()
	apply_dev()


static func save_settings() -> void:
	var config := ConfigFile.new()
	config.set_value(SECTION_CONTROLS, "mouse_sensitivity", mouse_sensitivity)
	config.set_value(SECTION_CONTROLS, "invert_y", invert_y)
	config.set_value(SECTION_AUDIO, "master_volume", master_volume)
	config.set_value(SECTION_AUDIO, "music_volume", music_volume)
	config.set_value(SECTION_AUDIO, "sfx_volume", sfx_volume)
	config.set_value(SECTION_VIDEO, "fullscreen", fullscreen)
	config.set_value(SECTION_VIDEO, "vsync", vsync)
	config.set_value(SECTION_WORLD, "seed", world_seed)
	config.set_value(SECTION_DEV, "godmode", godmode)
	config.set_value(SECTION_DEV, "time_scale", time_scale)
	config.save(CONFIG_PATH)
	apply_audio()
	apply_video()
	apply_dev()


static func apply_audio() -> void:
	_apply_bus_volume("Master", master_volume)
	_apply_bus_volume("Music", music_volume)
	_apply_bus_volume("SFX", sfx_volume)


static func _apply_bus_volume(bus_name: String, linear_volume: float) -> void:
	var bus_index := AudioServer.get_bus_index(bus_name)
	if bus_index < 0:
		return
	var volume := clampf(linear_volume, 0.0, 1.0)
	var db := -80.0 if volume <= 0.001 else linear_to_db(volume)
	AudioServer.set_bus_volume_db(bus_index, db)


static func apply_video() -> void:
	# DisplayServer calls are harmless with the headless dummy driver.
	if fullscreen:
		DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_FULLSCREEN)
	else:
		DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_WINDOWED)
	if vsync:
		DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_ENABLED)
	else:
		DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)


static func apply_dev() -> void:
	Engine.time_scale = clampf(time_scale, 0.1, 3.0)


## Integer seed for Island.new(). The default phrase keeps the original
## island; any other seed text is hashed by SeedGenerator.
static func island_seed_value() -> int:
	if world_seed.strip_edges().to_lower() == DEFAULT_SEED:
		return DEFAULT_ISLAND_SEED
	return SeedGenerator.seed_to_int(world_seed)


static func reset_defaults() -> void:
	mouse_sensitivity = 0.0022
	invert_y = false
	master_volume = 0.8
	music_volume = 0.8
	sfx_volume = 0.8
	fullscreen = false
	vsync = true
	world_seed = DEFAULT_SEED
	godmode = false
	time_scale = 1.0
	save_settings()
