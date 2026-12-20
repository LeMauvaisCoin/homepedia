import { useId } from "react";

export function Skyline({ paris }: { paris: boolean }) {
  const id = useId();

  return (
    <svg
      className="absolute text-atlas-soft right-0 bottom-0 h-full w-auto max-w-full"
      preserveAspectRatio="xMaxYMax meet"
      viewBox="0 0 760 196"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id={id} x1="0" x2="1">
          <stop stopColor="currentColor" />
          <stop offset="1" stopColor="currentColor" stopOpacity="0" />
        </linearGradient>
        <pattern
          id={id + "windows"}
          width="8"
          height="10"
          patternUnits="userSpaceOnUse"
        >
          <rect
            width="3"
            height="6"
            rx=".7"
            fill="var(--primary)"
            opacity=".42"
          />
        </pattern>
      </defs>
      <circle cx="546" cy="106" r="77" fill="var(--chart-1)" />
      <path
        d="M75 132Q200 100 284 127T460 120T680 102L760 76V196H0Z"
        fill="var(--chart-1)"
        opacity=".48"
      />
      <g
        stroke="var(--atlas-ink)"
        fill="none"
        strokeLinecap="round"
        strokeWidth="1.5"
      >
        {[
          [279, 57],
          [302, 49],
          [322, 63],
          [586, 33],
          [607, 43],
        ].map(([x, y]) => (
          <path
            key={x}
            transform={"translate(" + x + " " + y + ")"}
            d="M0 0Q5 0 8 4Q11 0 16 0"
          />
        ))}
      </g>
      {paris && (
        <g fill="currentColor" className="text-atlas-ink">
          <path
            d="M432 13h2v13h4v5h-1c0 39 15 91 56 136h-17c-13-37-73-37-86 0h-17c41-45 56-97 56-136h-1v-5h4zm1 41-9 48h18zm-12 57-10 20h44l-10-20z"
            fillRule="evenodd"
          />
          <path d="M413 98h40v6h-40zM398 128h70v7h-70zM426 29h14v4h-14z" />
          <path
            opacity=".6"
            d="M626 126V98h4V83h2v-7h2v7h2v15h5V78q0-13 12-18v-6h2v6q12 5 12 18v20h4V83h2v-7h2v7h2v15h4v28z"
          />
        </g>
      )}
      <g fill="var(--chart-2)" opacity=".75">
        {Array.from({ length: 42 }, (_, i) => (
          <rect
            key={i}
            x={i * 19}
            y={110 + ((i * 17) % 36)}
            width="20"
            height="70"
          />
        ))}
      </g>
      {Array.from({ length: 19 }, (_, i) => {
        const h = 23 + ((i * 11) % 31);

        return (
          <g key={i} transform={"translate(" + i * 41 + " " + (168 - h) + ")"}>
            <path
              d="M0 2 6-7H29V-13H33V-7H36L42 2Z"
              fill="var(--primary)"
              opacity=".85"
            />
            <rect
              width="42"
              height={h}
              fill={
                i % 3 === 0
                  ? "var(--chart-2)"
                  : i % 3 === 1
                    ? "var(--chart-1)"
                    : "var(--background)"
              }
            />
            <rect
              x="4"
              y="4"
              width="35"
              height={h - 4}
              fill={"url(#" + id + "windows)"}
            />
            <path d="M0 13H42M0 26H42" stroke="var(--primary)" opacity=".3" />
          </g>
        );
      })}
      <rect y="165" width="760" height="31" fill="var(--chart-1)" />
      <g fill="var(--primary)">
        <path d="M0 160H760V175H0Z" />
        {Array.from({ length: 8 }, (_, i) => (
          <path
            key={i}
            transform={"translate(" + i * 105 + " 0)"}
            d="M0 174H105V192H99C93 169 12 169 6 192H0Z"
          />
        ))}
        {[125, 140, 188, 207, 220, 329, 534, 558, 568, 696, 718, 752].map(
          (x) => (
            <g key={x}>
              <ellipse
                cx={x}
                cy={147 + (x % 6)}
                rx={10 + (x % 5)}
                ry={13 + (x % 10)}
              />
              <rect x={x - 1} y="151" height="15" width="2" />
            </g>
          ),
        )}
      </g>
      <path
        d="M180 190h120m14 0h27m80-5h64m52 5h99m-250 3h47m264-7h45"
        stroke="var(--background)"
        strokeWidth="2"
        opacity=".8"
      />
      <rect width="300" height="196" fill={"url(#" + id + ")"} />
    </svg>
  );
}
