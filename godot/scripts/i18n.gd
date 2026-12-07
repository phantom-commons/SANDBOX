extends Node
## Autoload singleton. Keeps UI text in English by default; Spanish is a runtime option.
## Game code and notes stay in English; only the displayed strings are translated.

signal language_changed(language: int)

const EN: int = 0
const ES: int = 1

var language: int = EN

const STRINGS := {
	EN: {
		"objective": "Explore the island. Gather torches, swim, climb the mountain, fly to space. F1 Options.",
		"controls": "WASD move | SHIFT sprint | SPACE jump/swim up/jetpack | CTRL dive | E pick up | G drop | LMB use/throw | RMB grab | 1-6/wheel slot | F flashlight | F1 options",
		"hud_stats": "ALT %.1f m   SPEED %.1f m/s   VERT %+.1f m/s\nGRAVITY %.2f m/s²   AIR %d%%   %s",
		"hud_time": "TIME %02d:%02d",
		"hud_weight": "CARRY %.1f / %.0f kg   SPEED x%.2f",
		"hud_fuel": "JETPACK FUEL %d%%",
		"zone_sea": "SWIMMING", "zone_under": "UNDERWATER", "zone_land": "", "zone_high": "HIGH ALTITUDE", "zone_space": "SPACE",
		"prompt_pickup": "[E] Pick up %s x%d (%.1f kg)",
		"prompt_grab": "[RMB] Grab %s (%.0f kg)",
		"prompt_heavy": "%s (%.0f kg) - too heavy to lift, push it",
		"msg_too_heavy": "Too heavy.",
		"msg_place_ground": "Aim at the ground to place a torch.",
		"msg_jetpack": "Jetpack equipped: hold SPACE in the air (SHIFT for boost).",
		"msg_respawn": "Lost at sea. Back to the island.",
		"item_torch": "Torch", "item_lantern": "Lantern", "item_flare": "Flare", "item_rock": "Rock", "item_log": "Log", "item_jetpack": "Jetpack",
		"prop_crate": "Crate", "prop_barrel": "Barrel", "prop_anvil": "Anvil",
		"settings": "Options",
		"language": "Language",
		"english": "English",
		"spanish": "Español",
		"close": "Close",
		"apartment_found": "Apartment model loaded from Blender.",
		"apartment_missing": "Apartment model missing: export it from Blender first.",
	},
	ES: {
		"objective": "Explora la isla. Junta antorchas, nada, sube la montaña, vuela al espacio. F1 Opciones.",
		"controls": "WASD mover | SHIFT correr | ESPACIO saltar/subir/jetpack | CTRL bucear | E recoger | G soltar | Clic izq usar/lanzar | Clic der agarrar | 1-6/rueda ranura | F linterna | F1 opciones",
		"hud_stats": "ALT %.1f m   VEL %.1f m/s   VERT %+.1f m/s\nGRAVEDAD %.2f m/s²   AIRE %d%%   %s",
		"hud_time": "HORA %02d:%02d",
		"hud_weight": "CARGA %.1f / %.0f kg   VELOCIDAD x%.2f",
		"hud_fuel": "COMBUSTIBLE %d%%",
		"zone_sea": "NADANDO", "zone_under": "BAJO EL AGUA", "zone_land": "", "zone_high": "GRAN ALTITUD", "zone_space": "ESPACIO",
		"prompt_pickup": "[E] Recoger %s x%d (%.1f kg)",
		"prompt_grab": "[Clic der] Agarrar %s (%.0f kg)",
		"prompt_heavy": "%s (%.0f kg) - muy pesado para levantar, empújalo",
		"msg_too_heavy": "Demasiado pesado.",
		"msg_place_ground": "Apunta al suelo para colocar una antorcha.",
		"msg_jetpack": "Jetpack equipado: mantén ESPACIO en el aire (SHIFT para impulso).",
		"msg_respawn": "Perdido en el mar. De vuelta a la isla.",
		"item_torch": "Antorcha", "item_lantern": "Linterna de aceite", "item_flare": "Bengala", "item_rock": "Roca", "item_log": "Tronco", "item_jetpack": "Jetpack",
		"prop_crate": "Caja", "prop_barrel": "Barril", "prop_anvil": "Yunque",
		"settings": "Opciones",
		"language": "Idioma",
		"english": "English",
		"spanish": "Español",
		"close": "Cerrar",
		"apartment_found": "Modelo del departamento cargado desde Blender.",
		"apartment_missing": "Falta el modelo: expórtalo desde Blender primero.",
	},
}


func _ready() -> void:
	var config := ConfigFile.new()
	if config.load("user://sandbox.cfg") == OK:
		language = clampi(config.get_value("settings", "language", EN), EN, ES)


func t(key: String) -> String:
	var table: Dictionary = STRINGS.get(language, STRINGS[EN])
	return String(table.get(key, key))


func set_language(value: int) -> void:
	language = clampi(value, EN, ES)
	var config := ConfigFile.new()
	config.set_value("settings", "language", language)
	config.save("user://sandbox.cfg")
	language_changed.emit(language)
