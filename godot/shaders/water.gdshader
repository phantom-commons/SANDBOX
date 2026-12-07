shader_type spatial;
render_mode cull_disabled, specular_schlick_ggx;

uniform vec4 shallow_color : source_color = vec4(0.12, 0.5, 0.58, 1.0);
uniform vec4 deep_color : source_color = vec4(0.02, 0.13, 0.28, 1.0);
uniform float wave_height = 0.12;

void vertex() {
	vec3 w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	VERTEX.y += sin(w.x * 0.08 + TIME * 1.1) * wave_height + cos(w.z * 0.06 + TIME * 0.8) * wave_height * 0.8;
}

void fragment() {
	float fresnel = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 3.0);
	ALBEDO = mix(shallow_color.rgb, deep_color.rgb, 0.55 - fresnel * 0.4);
	ROUGHNESS = 0.06;
	METALLIC = 0.05;
	SPECULAR = 0.7;
	ALPHA = mix(0.72, 0.95, fresnel);
}
