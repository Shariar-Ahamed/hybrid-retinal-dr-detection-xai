import React from "react";

export interface RetinalFundusIllustrationProps {
  heatmapOpacity?: number;
  showMarkers?: boolean;
  className?: string;
}

/**
 * Clean, medically-grounded vector illustration of a color retinal fundus scan
 * (optic disc, macular fovea, superior/inferior vascular arcades) with an optional
 * illustrative spatial attention overlay controlled by `heatmapOpacity` (0..1).
 */
export function RetinalFundusIllustration({
  heatmapOpacity = 0,
  showMarkers = true,
  className = "",
}: RetinalFundusIllustrationProps) {
  const clampedOpacity = Math.max(0, Math.min(1, heatmapOpacity));

  return (
    <svg
      viewBox="0 0 360 280"
      role="img"
      aria-label="Illustrative retinal fundus scan visualization"
      className={`w-full h-auto rounded-xl bg-[#0B1120] ${className}`}
    >
      <defs>
        <radialGradient id="fundusField" cx="50%" cy="50%" r="48%">
          <stop offset="0%" stopColor="#D96838" />
          <stop offset="52%" stopColor="#B84A24" />
          <stop offset="85%" stopColor="#7C2D12" />
          <stop offset="100%" stopColor="#3B1307" />
        </radialGradient>
        <radialGradient id="opticDisc" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor="#FEF3C7" />
          <stop offset="65%" stopColor="#FCD34D" stopOpacity="0.9" />
          <stop offset="100%" stopColor="#F59E0B" stopOpacity="0.25" />
        </radialGradient>
        <radialGradient id="maculaShade" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor="#5C1D0C" stopOpacity="0.68" />
          <stop offset="100%" stopColor="#9A3412" stopOpacity="0" />
        </radialGradient>
        <radialGradient id="gradcamHotspot1" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor="#EF4444" stopOpacity="0.88" />
          <stop offset="45%" stopColor="#F59E0B" stopOpacity="0.58" />
          <stop offset="78%" stopColor="#10B981" stopOpacity="0.22" />
          <stop offset="100%" stopColor="#2563EB" stopOpacity="0" />
        </radialGradient>
        <radialGradient id="gradcamHotspot2" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor="#F59E0B" stopOpacity="0.72" />
          <stop offset="55%" stopColor="#10B981" stopOpacity="0.28" />
          <stop offset="100%" stopColor="#2563EB" stopOpacity="0" />
        </radialGradient>
        <clipPath id="fundusClip">
          <circle cx="180" cy="140" r="118" />
        </clipPath>
      </defs>

      {/* Camera margin */}
      <rect width="360" height="280" fill="#0B1120" rx="12" />

      {/* Circular Retinal Field */}
      <g clipPath="url(#fundusClip)">
        <circle cx="180" cy="140" r="118" fill="url(#fundusField)" />

        {/* Macula / Fovea subtle darkening */}
        <circle cx="204" cy="144" r="36" fill="url(#maculaShade)" />
        <circle cx="204" cy="144" r="4" fill="#431407" opacity="0.55" />

        {/* Optic Disc (nasal side) */}
        <ellipse cx="128" cy="138" rx="19" ry="22" fill="url(#opticDisc)" />
        <ellipse cx="129" cy="138" rx="7" ry="9" fill="#FEF9C3" opacity="0.85" />

        {/* Major Retinal Vascular Arcades */}
        <g fill="none" strokeLinecap="round">
          {/* Superior temporal & nasal arcades */}
          <path
            d="M128 134 C140 94, 178 70, 232 82 C252 87, 266 98, 276 108"
            stroke="#7F1D1D"
            strokeWidth="3.4"
            opacity="0.78"
          />
          <path
            d="M128 132 C142 98, 174 78, 220 92"
            stroke="#991B1B"
            strokeWidth="2.1"
            opacity="0.72"
          />
          <path
            d="M124 134 C108 102, 92 78, 76 62"
            stroke="#7F1D1D"
            strokeWidth="2.8"
            opacity="0.75"
          />
          {/* Inferior temporal & nasal arcades */}
          <path
            d="M128 144 C144 186, 182 208, 236 196 C254 191, 268 180, 278 170"
            stroke="#7F1D1D"
            strokeWidth="3.4"
            opacity="0.78"
          />
          <path
            d="M128 146 C144 180, 178 198, 224 186"
            stroke="#991B1B"
            strokeWidth="2.0"
            opacity="0.7"
          />
          <path
            d="M124 144 C108 176, 92 200, 78 218"
            stroke="#7F1D1D"
            strokeWidth="2.7"
            opacity="0.72"
          />
          {/* Fine branching arterioles/venules */}
          <path
            d="M174 80 C186 98, 194 114, 198 126"
            stroke="#991B1B"
            strokeWidth="1.4"
            opacity="0.62"
          />
          <path
            d="M182 198 C192 180, 198 166, 202 156"
            stroke="#991B1B"
            strokeWidth="1.4"
            opacity="0.62"
          />
          <path
            d="M222 86 C238 102, 246 118, 250 130"
            stroke="#991B1B"
            strokeWidth="1.2"
            opacity="0.55"
          />
        </g>

        {/* Subtle illustrative microaneurysm & hard exudate spots */}
        {showMarkers && (
          <g>
            <circle cx="222" cy="116" r="2.5" fill="#450A0A" opacity="0.85" />
            <circle cx="233" cy="122" r="2.2" fill="#450A0A" opacity="0.85" />
            <circle cx="216" cy="166" r="2.8" fill="#450A0A" opacity="0.8" />
            <circle cx="192" cy="118" r="1.8" fill="#FDE68A" opacity="0.9" />
            <circle cx="196" cy="122" r="1.5" fill="#FEF08A" opacity="0.9" />
          </g>
        )}

        {/* Illustrative Grad-CAM spatial attention overlay */}
        {clampedOpacity > 0 && (
          <g opacity={clampedOpacity}>
            <circle cx="224" cy="120" r="44" fill="url(#gradcamHotspot1)" />
            <circle cx="206" cy="158" r="34" fill="url(#gradcamHotspot2)" />
          </g>
        )}
      </g>

      {/* Subtle reticle border around circular fundus field */}
      <circle
        cx="180"
        cy="140"
        r="118"
        fill="none"
        stroke="#334155"
        strokeWidth="1.2"
        strokeDasharray="4 4"
      />
    </svg>
  );
}
