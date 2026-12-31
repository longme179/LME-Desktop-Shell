#version 440
// SPDX-License-Identifier: AGPL-3.0-or-later

layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;

layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    vec2 itemSize;
    vec4 radii;
    vec4 tintColor;
    float polarity;
    float frostOpacity;
    float rim;
    float bevel;
    float sheen;
    float grain;
    float glassPad;
    float shadowAmt;
    vec2 pointerPos;
    float pointerStrength;
};

const vec2 lightDir = vec2(-0.5523364, -0.8336213);

float cornerRadius(vec2 p, vec2 b, vec4 r) {
    float rad = p.x > 0.0 ? (p.y > 0.0 ? r.z : r.y) : (p.y > 0.0 ? r.w : r.x);
    return min(max(rad, 0.0), min(b.x, b.y));
}

float sdRoundBox(vec2 p, vec2 b, vec4 r) {
    float rad = cornerRadius(p, b, r);
    vec2 q = abs(p) - b + rad;
    return min(max(q.x, q.y), 0.0) + length(max(q, vec2(0.0))) - rad;
}

vec2 sdRoundBoxGrad(vec2 p, vec2 b, vec4 r) {
    float rad = cornerRadius(p, b, r);
    vec2 s = vec2(p.x >= 0.0 ? 1.0 : -1.0, p.y >= 0.0 ? 1.0 : -1.0);
    vec2 q = abs(p) - b + rad;
    vec2 mq = max(q, vec2(0.0));
    float ml = length(mq);
    vec2 g = ml > 1e-5 ? (mq / ml) : (q.x > q.y ? vec2(1.0, 0.0) : vec2(0.0, 1.0));
    return s * g;
}

float ign(vec2 coord) {
    return fract(52.9829189 * fract(dot(coord, vec2(0.06711056, 0.00583715))));
}

void main() {
    vec2 pixelPos = qt_TexCoord0 * itemSize;
    vec2 p = pixelPos - itemSize * 0.5;
    vec2 halfB = max(itemSize * 0.5 - vec2(glassPad), vec2(0.0));
    float isLight = clamp(polarity, 0.0, 1.0);

    float dist = sdRoundBox(p, halfB, radii);
    float coverage = clamp(0.5 - dist, 0.0, 1.0);

    float shadow = 0.0;
    if (shadowAmt > 0.001 && dist > -1.0) {
        float sScale = min(shadowAmt, 3.5);
        float sdTight = sdRoundBox(p - vec2(0.0, 1.25), halfB, radii);
        float sdWide = sdRoundBox(p - vec2(0.0, 3.0), halfB, radii);
        float tight = 1.0 - smoothstep(-0.75, 3.5, sdTight);
        float wide = 1.0 - smoothstep(-1.5, 8.5, sdWide);
        float baseShadow = mix(0.14, 0.09, isLight);
        shadow = clamp((0.55 * tight + 0.45 * wide) * baseShadow * sScale, 0.0, mix(0.42, 0.28, isLight));
    }

    if (dist > 1.0) {
        fragColor = vec4(0.0, 0.0, 0.0, shadow) * qt_Opacity;
        return;
    }

    float t = max(-dist, 0.0);
    float bv = clamp(bevel, 0.3, 2.5);
    float rm = max(rim, 0.0);
    float sh = clamp(sheen, 0.0, 1.0);
    vec2 bodySize = max(halfB * 2.0, vec2(1.0));
    float uvY = clamp((p.y + halfB.y) / bodySize.y, 0.0, 1.0);

    float baseA = clamp(frostOpacity, 0.05, 0.96);
    vec3 premul = tintColor.rgb * baseA;
    float surfA = baseA;

    float outerHalo = exp(-t / 0.85) * (isLight < 0.5 ? 0.34 : 0.14);
    premul *= (1.0 - outerHalo);
    surfA = surfA + outerHalo * (1.0 - surfA);

    float specStrength = 0.0;
    if (rm > 0.0001 && t < max(6.0 * bv + 10.0, 20.0)) {
        vec2 grad = sdRoundBoxGrad(p, halfB, radii);
        float facing = dot(grad, lightDir);
        float pf = max(facing, 0.0);
        float nf = max(-facing, 0.0);
        float keyLobe = pf > 0.0 ? pow(pf, 1.55) : 0.0;
        float bounceLobe = nf > 0.0 ? 0.42 * pow(nf, 2.0) : 0.0;
        float specAniso = keyLobe + bounceLobe;

        float grooveCenter = max(2.0 * bv, 1.4);
        float grooveWidth = max(0.85 * bv, 0.55);
        float gx = (t - grooveCenter) / grooveWidth;
        float groove = exp(-gx * gx) * (0.35 + 0.65 * (keyLobe + 0.5 * bounceLobe)) * min(rm, 1.5);
        float grooveAmt = groove * mix(0.14, 0.08, isLight);
        premul *= (1.0 - grooveAmt);
        surfA = surfA + grooveAmt * 0.25 * (1.0 - surfA);

        float hair = smoothstep(0.0, 0.65, t) * exp(-max(t - 0.65, 0.0) / (0.85 * bv + 0.25));
        float broad = exp(-t / (3.8 * bv + 1.2)) * keyLobe;
        float darkSpec = rm * (hair * (0.09 + 0.46 * specAniso) + broad * 0.11);
        float lightSpec = rm * (hair * (0.14 + 0.62 * specAniso) + broad * 0.16);
        specStrength = mix(darkSpec, lightSpec, isLight);
    }

    float oneMinusY = clamp(1.0 - uvY, 0.0, 1.0);
    float topFalloff = oneMinusY > 0.0 ? pow(oneMinusY, 1.65) : 0.0;
    float sheenAmt = topFalloff * sh * (isLight < 0.5 ? 0.12 : 0.20);

    float glintAmt = 0.0;
    if (pointerStrength > 0.001) {
        vec2 localPos = pixelPos - vec2(glassPad);
        vec2 dPtr = localPos - pointerPos;
        float ptrDistSq = dot(dPtr, dPtr);
        float faceRadius = clamp(min(bodySize.x, bodySize.y) * 0.65, 48.0, 180.0);
        float rimRadius = clamp(min(bodySize.x, bodySize.y) * 0.45, 36.0, 120.0);
        float faceBloom = exp(-ptrDistSq / (faceRadius * faceRadius * 0.32));
        float rimProximity = exp(-ptrDistSq / (rimRadius * rimRadius * 0.22));
        float rimBand = exp(-t / (1.8 * bv + 1.0));
        glintAmt = pointerStrength * (
            faceBloom * mix(0.075, 0.11, isLight)
            + rimProximity * rimBand * mix(0.28, 0.36, isLight) * min(rm, 1.5)
        );
    }

    vec3 specColor = mix(vec3(0.96, 0.98, 1.0), vec3(1.0), isLight);
    float lightAmt = clamp(specStrength + sheenAmt + glintAmt, 0.0, 0.95);
    premul = specColor * lightAmt + premul * (1.0 - lightAmt);
    surfA = lightAmt + surfA * (1.0 - lightAmt);

    if (grain > 0.0001) {
        float tri = ign(gl_FragCoord.xy) + ign(gl_FragCoord.xy + vec2(5.588238, 17.137)) - 1.0;
        premul += vec3(tri * grain) * surfA;
    }

    premul = clamp(premul, vec3(0.0), vec3(surfA));
    float outA = surfA * coverage + shadow * (1.0 - coverage);
    fragColor = vec4(premul * coverage, clamp(outA, 0.0, 1.0)) * qt_Opacity;
}
