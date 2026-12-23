import { useId } from "react";
import { Skyline } from "./skyline";

const ink = "#213951",
  shade = "#475873",
  tile = "#b34433",
  clay = "#e37347",
  peach = "#ffb571",
  ivory = "#fff2d6",
  stone = "#fbd19d",
  sea = "#378d96",
  teal = "#15515e",
  blue = "#86c7c8";

function Street({
  x,
  y,
  n,
  width = 34,
  gables = false,
  half = false,
}: {
  x: number;
  y: number;
  n: number;
  width?: number;
  gables?: boolean;
  half?: boolean;
}) {
  return (
    <g transform={"translate(" + x + " " + y + ")"}>
      {Array.from({ length: n }, (_, i) => {
        const h = 25 + ((i * 19 + 3) % 30);
        const facing = [stone, ivory, peach, clay, ivory][i % 5];

        const roof = gables
          ? "M-1 0 L" + width / 2 + " -23 L" + (width + 1) + " 0Z"
          : "M-1 0 L5 -9 H" + (width - 6) + " L" + (width + 1) + " 0Z";

        return (
          <g key={i} transform={"translate(" + i * width + " " + -h + ")"}>
            <path d={roof} fill={i % 3 === 0 ? shade : tile} />
            <rect
              x={width - 9}
              y="-12"
              width="4"
              height="11"
              fill={i % 3 === 0 ? ink : tile}
            />
            {gables && (
              <path
                d={"M3 0L" + width / 2 + " -19L" + (width - 3) + " 0"}
                fill={facing}
              />
            )}
            <rect width={width} height={h} fill={facing} />
            <rect
              width={width * 0.25}
              height={h}
              x={width * 0.75}
              fill={tile}
              opacity=".2"
            />
            <path
              d={"M0 2H" + width + "M0 15H" + width}
              stroke={half ? ink : ivory}
              strokeWidth="1.5"
            />
            {Array.from({ length: Math.floor(h / 12) }, (_row, j) => (
              <g
                key={j}
                transform={"translate(0 " + (j * 12 + 5) + ")"}
                fill={ink}
                opacity=".84"
              >
                <path
                  d={
                    "M4 0h3v6H4z M" +
                    (width / 2 - 2) +
                    " 0h3v6h-3z M" +
                    (width - 8) +
                    " 0h3v6h-3z"
                  }
                />
                {half && (
                  <path
                    d={"M0 -3L" + width + " 9V-3L0 9Z"}
                    fill="none"
                    stroke={ink}
                    strokeWidth="1.5"
                  />
                )}
              </g>
            ))}
          </g>
        );
      })}
    </g>
  );
}

function Trees({ spots, y = 164 }: { spots: number[]; y?: number }) {
  return (
    <g>
      {spots.map((x, i) => (
        <g key={x} transform={"translate(" + x + " " + y + ")"}>
          <path d="M-1 0V-18H1V0" fill={ink} />
          <ellipse
            cy={-22 - (i % 3) * 3}
            rx={8 + (i % 4)}
            ry={13 + (i % 3) * 4}
            fill={i % 2 ? teal : ink}
          />
          <path d="M-2 -10Q-13 -21 -3 -32Z" fill={sea} opacity=".55" />
        </g>
      ))}
    </g>
  );
}

function Bridge({
  color = ink,
  y = 161,
  span = 84,
}: {
  color?: string;
  y?: number;
  span?: number;
}) {
  return (
    <g transform={"translate(0 " + y + ")"}>
      <path d="M0 -5H600M0 -1H600" stroke={color} strokeWidth="1.8" />
      {Array.from({ length: Math.ceil(600 / span) }, (_, i) => (
        <g
          key={i}
          transform={"translate(" + span * i + " 0) scale(" + span / 84 + " 1)"}
        >
          <path d="M0 -1H84V23H79C75 0 9 0 5 23H0Z" fill={color} />
          <path
            d="M8 20C18 -1 67 0 77 20M0 2H84"
            stroke={peach}
            strokeWidth="2"
            fill="none"
          />
          <path
            d="M-3 -5V1M5 -5V1M13 -5V1M21 -5V1M29 -5V1M37 -5V1M45 -5V1M53 -5V1M61 -5V1M69 -5V1M77 -5V1"
            stroke={color}
          />
        </g>
      ))}
    </g>
  );
}

function Dome({
  x,
  y,
  scale = 1,
  color = teal,
}: {
  x: number;
  y: number;
  scale?: number;
  color?: string;
}) {
  return (
    <g transform={"translate(" + x + " " + y + ") scale(" + scale + ")"}>
      <path d="M-31 0V-40H31V0" fill={ivory} />
      <path d="M1 0V-40H31V0" fill={stone} />
      <path d="M-35 -39Q-31 -66 -6 -74V-84H6V-74Q32 -65 35 -39Z" fill={color} />
      <path
        d="M-25 -40Q-22 -63 -4 -73M-13 -40L-3 -73M10 -40L3 -73M-7 -84Q0 -96 7 -84M0 -90V-101"
        stroke={peach}
        strokeWidth="2"
        fill="none"
      />
      <path d="M-35 -39H35 M-31 -12H31" stroke={tile} strokeWidth="4" />
      {[-24, -12, 0, 12, 24].map((offset) => (
        <path
          key={offset}
          transform={"translate(" + offset + " 0)"}
          d="M-3 -18V-29A3 3 0 0 1 3 -29V-18Z"
          fill={ink}
        />
      ))}
    </g>
  );
}

function Paris() {
  return (
    <>
      <path d="M315 127Q460 35 600 92V165H315Z" fill={peach} />
      <Dome x={477} y={118} scale={0.65} color={shade} />
      <Dome x={511} y={114} scale={0.92} color={shade} />
      <Dome x={543} y={118} scale={0.56} color={shade} />
      <Street x={-5} y={163} n={9} width={30} />
      <Street x={362} y={162} n={8} width={32} />
      <g transform="translate(316 0)">
        <path
          d="M-60 163Q-10 110 -4 35H4Q11 110 60 163H44C35 131 -35 131 -44 163ZM0 61L-10 100H10ZM-12 108L-22 125H22L12 108Z"
          fill={ink}
          fillRule="evenodd"
        />
        <path
          d="M0 13V34M-6 34H6M-8 39H8M-22 104H22M-37 129H37"
          stroke={ink}
          strokeWidth="4"
        />
        <path
          d="M-50 157L-38 145L-41 142L-29 135M-25 122L-18 117L-20 114L-15 110M-9 96L-5 80M-27 131H30M-17 105H17"
          fill="none"
          stroke={peach}
          strokeWidth="2"
        />
      </g>
      <Trees spots={[110, 131, 165, 222, 238, 394, 407, 422, 554, 571]} />
      <Bridge span={105} />
    </>
  );
}

function Lyon() {
  return (
    <>
      <path d="M0 93L145 78Q244 63 292 79L421 133L600 123V161H0Z" fill={tile} />
      <path d="M0 104Q186 63 278 82T431 141V164H0Z" fill={clay} />
      <g transform="translate(236 75)">
        <path d="M-47 4V-17H-39V-27H-22V-14H21V-29H38V-16H46V4Z" fill={ivory} />
        <path
          d="M-19 -12L-7 -24H15L27 -12ZM-58 -5L-47 -20L-35 -5"
          fill={shade}
        />
        {[-43, -26, 20, 37].map((x, i) => (
          <g transform={"translate(" + x + " 0)"} key={x}>
            <rect
              x="-6"
              y="-32"
              width="12"
              height="36"
              fill={i % 2 ? stone : ivory}
            />
            <path
              d="M-7 -32L0 -47L7 -32ZM-3 -26H-1V-17H-3ZM1 -26H3V-17H1Z"
              fill={ink}
            />
            <path d="M0 -45V-52M-2 -49H2" stroke={ink} />
          </g>
        ))}
        <path d="M-14 3V-7Q-8 -17 -2 -7V3M3 3V-7Q9 -17 15 -7V3" fill={tile} />
        <path
          d="M-87 5L-78 -33L-69 5M-78 -33V-53M-84 -17H-72M-82 -24H-74"
          stroke={shade}
          strokeWidth="2"
          fill="none"
        />
      </g>
      <path d="M408 138V69L426 38L444 69V138Z" fill={tile} />
      <path d="M408 69L426 38L444 69ZM472 142V68L496 50V142Z" fill={shade} />
      <path d="M426 69H444V136H426ZM474 70L487 62V138H474Z" fill={clay} />
      <path
        d="M412 75H440M412 81H440M412 87H440M412 93H440M412 99H440M496 51V24"
        stroke={stone}
        strokeWidth="2"
      />
      <Street x={10} y={141} n={10} width={33} />
      <Street x={-3} y={164} n={22} width={28} />
      <Trees spots={[85, 102, 142, 366, 372, 515, 534, 582]} />
      <path d="M110 164H529V170H110" fill={ink} />
      <path
        d="M192 162V134H206V162M439 162V134H453V162M110 166L199 136Q323 184 446 136L529 166"
        stroke={tile}
        fill="none"
        strokeWidth="4"
      />
      <path
        d="M220 144V164M240 151V164M260 156V164M280 160V164M365 160V164M385 155V164M405 150V164M425 144V164"
        stroke={ink}
      />
      <path d="M189 169H210V182H189ZM435 169H457V182H435Z" fill={teal} />
    </>
  );
}

function Marseille() {
  return (
    <>
      <path
        d="M0 79L54 89L156 121L247 101L317 67L365 71L491 110L600 75V161H0"
        fill={clay}
      />
      <path d="M100 149L179 106L263 92L314 75L391 85L520 145Z" fill={tile} />
      <g transform="translate(330 71)">
        <path d="M-28 2V-12H-13V-41H0V-17H26V3" fill={ivory} />
        <path
          d="M-15 -41L-6 -50L2 -41M-10 -28V-35Q-7 -40 -4 -35V-28M5 -17Q13 -34 22 -17"
          fill={ink}
        />
        <path d="M-6 -49V-59" stroke={tile} strokeWidth="4" />
        <circle cx="-6" cy="-61" r="2.5" fill={tile} />
        <path
          d="M-14 -24H1M-14 -19H1M-14 -13H24M-25 -8H26M-25 -4H26"
          stroke={shade}
          strokeWidth="2"
        />
      </g>
      <Street x={0} y={160} n={20} width={30} />
      <path d="M0 154H600V162H0" fill={ink} />
      {[30, 85, 155, 199, 254, 361, 397, 470, 512, 584].map((x, i) => (
        <g
          key={x}
          transform={"translate(" + x + " " + (164 + 6 * (i % 3)) + ")"}
        >
          <path d="M-28 -7H28L20 1H-20Z" fill={i % 3 === 0 ? ink : ivory} />
          <path d="M0 -7V-72" stroke={ink} strokeWidth="1.6" />
          {i % 2 === 0 && (
            <path d="M-3 -67V-12H-25ZM3 -50L23 -14H3" fill={ivory} />
          )}
          <path d="M0 -71H14L0 -65Z" fill={tile} />
        </g>
      ))}
    </>
  );
}

function Toulouse() {
  return (
    <>
      <Street x={0} y={158} n={20} width={31} />
      <path d="M110 159V130L190 117L270 122L323 112L391 132V158Z" fill={tile} />
      <Dome x={277} y={141} scale={1.3} />
      <path d="M132 160V130H382V160" fill={clay} />
      <path d="M132 134H382M135 152H379" stroke={stone} strokeWidth="3" />
      {Array.from({ length: 19 }, (_, i) => (
        <path
          key={i}
          d="M0 148V141Q3 136 6 141V148"
          transform={"translate(" + (140 + i * 13) + " 0)"}
          fill={ink}
        />
      ))}
      <g transform="translate(460 134)">
        {[0, 1, 2, 3].map((i) => (
          <path
            key={i}
            d="M-22 0V-15H22V0Z"
            fill={tile}
            stroke={stone}
            strokeWidth="2"
            transform={
              "translate(0 " + -i * 15 + ") scale(" + (1 - i * 0.1) + " 1)"
            }
          />
        ))}
        <path d="M-15 -60L0 -104L15 -60" fill={ink} />
        <path
          d="M-7 -55V-46M0 -55V-46M7 -55V-46M-9 -39V-31M0 -39V-31M9 -39V-31"
          stroke={ivory}
          strokeWidth="3"
        />
      </g>
      <Trees spots={[100, 117, 185, 350, 375, 398, 417, 501, 515, 559]} />
      <Bridge color={tile} y={155} span={106} />
      {[106, 212, 318, 424, 530].map((x) => (
        <circle key={x} cx={x} cy="165" r="5" fill={ink} />
      ))}
    </>
  );
}

function Nice() {
  return (
    <>
      <path
        d="M0 123L125 57L223 103L343 88L438 58L521 90L600 62V163H0"
        fill={blue}
      />
      <Street x={-2} y={159} n={17} width={36} />
      <path d="M152 151V91L329 91V151" fill={ivory} />
      <path d="M143 90L165 72H318L340 90" fill={shade} />
      <Dome x={287} y={114} scale={0.94} color={tile} />
      <path
        d="M164 109H320M164 126H320M164 142H320"
        stroke={shade}
        strokeDasharray="4 7"
        strokeWidth="9"
      />
      <path d="M0 147Q262 136 605 172V189Q241 151 0 174Z" fill={stone} />
      {[135, 365, 424, 477, 520, 564].map((x, i) => (
        <g
          key={x}
          transform={
            "translate(" +
            x +
            " " +
            (146 + i * 3) +
            ") scale(" +
            (i === 0 ? 1 : 1.34 - i * 0.15) +
            ")"
          }
        >
          <path
            d="M0 0Q-10 -52 1 -79"
            fill="none"
            stroke={ink}
            strokeWidth="6"
          />
          {[0, 45, 95, 160, 212, 267, 309].map((deg) => (
            <path
              key={deg}
              transform={"translate(1 -79) rotate(" + deg + ")"}
              fill={deg % 2 ? teal : ink}
              d="M0 0Q16 -18 36 2L22 -2L23 2L12 -2L14 3Z"
            />
          ))}
        </g>
      ))}
      <path
        d="M0 166Q250 135 600 184"
        stroke={ivory}
        strokeWidth="4"
        fill="none"
      />
    </>
  );
}

function Nantes() {
  return (
    <>
      <Street x={-4} y={160} n={17} width={36} />
      <path d="M135 156V94H370V156" fill={stone} />
      <path d="M134 94L163 60H347L375 94" fill={shade} />
      <path
        d="M156 105H346M156 119H346"
        stroke={ink}
        strokeWidth="8"
        strokeDasharray="4 10"
      />
      <path d="M140 123H390V156H140" fill={peach} />
      {[135, 210, 315, 375].map((x, i) => (
        <g transform={"translate(" + x + " " + (i % 2 ? 0 : 14) + ")"} key={x}>
          <path d="M-25 146V83H25V146" fill={ivory} />
          <path d="M0 146V83H25V146" fill={stone} />
          <path d="M-30 83L0 28L30 83ZM-27 90H27V96H-27Z" fill={ink} />
          <path
            d="M-13 107V118M-2 107V118M11 107V118M0 27V17"
            stroke={tile}
            strokeWidth="4"
          />
          <path d="M0 17L15 21L0 25" fill={clay} />
        </g>
      ))}
      <path
        d="M430 157L457 98V65H475V98L495 158H480L464 115L446 157Z"
        fill={clay}
      />
      <path
        d="M450 82L528 19L456 60L410 50L410 64Z"
        fill={peach}
        stroke={tile}
        strokeWidth="3"
      />
      <path
        d="M528 19V106M428 53L465 28L527 19"
        fill="none"
        stroke={ink}
        strokeWidth="2"
      />
      <Trees spots={[93, 108, 264, 277, 382, 404, 543, 560]} />
      <path d="M0 156H600V165H0" fill={teal} />
    </>
  );
}

function Montpellier() {
  return (
    <>
      <Street x={0} y={162} n={18} />
      <g transform="translate(290 38)">
        <path d="M-54 101V32H54V101M-44 32Q0 -32 44 32Z" fill={ivory} />
        <path d="M-46 35Q0 -33 46 35" fill={teal} />
        <path
          d="M-38 34Q0 -21 38 34M0 2V16"
          stroke={peach}
          strokeWidth="2"
          fill="none"
        />
        <path
          d="M-60 35H60M-52 46H52M-60 92H60"
          stroke={clay}
          strokeWidth="5"
        />
        {[-43, -27, -11, 5, 21, 37].map((x) => (
          <rect key={x} x={x} y="50" width="9" height="38" fill={shade} />
        ))}
      </g>
      <g transform="translate(460 81)">
        <path d="M-56 79V0H56V79H30V46A30 30 0 0 0 -30 46V79Z" fill={stone} />
        <path
          d="M-60 0H60M-60 9H60M-49 14V77M49 14V77"
          stroke={tile}
          strokeWidth="6"
        />
      </g>
      <Trees spots={[98, 119, 204, 217, 380, 368, 520, 539]} />
      <Bridge span={42} y={133} color={tile} />
      <Bridge span={42} y={158} color={tile} />
    </>
  );
}

function Strasbourg() {
  return (
    <>
      <g transform="translate(367 125)">
        <path
          d="M-65 0V-44L-33 -77V-110L-29 -123L-24 -110V-72L-3 -42V0ZM-38 0V-72H13V-54L38 -39V0"
          fill={tile}
        />
        <path
          d="M-45 0V-63H-33L-29 -113L-22 -63H-8V0M-7 0V-47L18 -64L57 -41V0"
          fill={clay}
        />
        <path
          d="M-39 -65L-29 -114L-16 -65ZM-44 -63H-13M-40 -58V-29M-29 -58V-29M-19 -58V-29M-29 -113V-122"
          stroke={ink}
          strokeWidth="3"
          fill="none"
        />
        <circle
          cx="7"
          cy="-26"
          r="13"
          stroke={peach}
          strokeWidth="4"
          fill={shade}
        />
      </g>
      <Street x={-6} y={160} n={8} width={40} gables half />
      <Street x={363} y={160} n={6} width={43} gables half />
      <Trees spots={[125, 150, 276, 293, 420, 522, 548]} />
      <Bridge color={shade} span={115} />
    </>
  );
}

function Bordeaux() {
  return (
    <>
      <Street x={0} y={162} n={18} />
      <path d="M98 150V98H558V150" fill={stone} />
      <path d="M92 98L122 74H542L565 98" fill={shade} />
      <path
        d="M116 112H544M116 130H544"
        stroke={ink}
        strokeDasharray="6 7"
        strokeWidth="12"
      />
      {[152, 330, 508].map((x) => (
        <g key={x} transform={"translate(" + x + " 0)"}>
          <path d="M-48 151V81H48V151" fill={ivory} />
          <path d="M-48 80L-36 49H36L48 80" fill={ink} />
          <path
            d="M-55 86L0 58L55 86ZM-56 89H56M-57 145H57"
            stroke={clay}
            fill={stone}
            strokeWidth="4"
          />
          {[-38, -24, -10, 4, 18, 32].map((j) => (
            <path
              key={j}
              d="M0 138V102Q4 92 8 102V138"
              fill={shade}
              transform={"translate(" + j + " 0)"}
            />
          ))}
        </g>
      ))}
      <path d="M0 149H600V160H0M92 169H567L504 182H146Z" fill={ivory} />
      <path
        d="M147 175H514M239 182H405"
        stroke={clay}
        strokeWidth="4"
        strokeDasharray="29 9"
      />
      <Trees spots={[86, 98, 220, 237, 411, 438, 571]} />
    </>
  );
}

function Lille() {
  return (
    <>
      <path
        d="M388 135V78L397 74V51L401 49L412 11L423 49L427 51V74L436 78V135"
        fill={ink}
      />
      <path d="M394 130V81H430V130M402 71V56H422V71" fill={peach} />
      <circle cx="412" cy="93" r="9" fill={ivory} />
      <path d="M412 86V93L418 94M400 64H425" stroke={ink} strokeWidth="2" />
      <Street x={-4} y={166} n={15} width={41} gables />
      <path d="M150 154V90H357V154" fill={tile} />
      <path d="M142 90L159 62H348L366 90" fill={shade} />
      {[175, 228, 281, 334].map((x) => (
        <g key={x} transform={"translate(" + x + " 0)"}>
          <path
            d="M-21 149V83H-15V74H-9V64H-5V55L0 47L5 55V64H9V74H15V83H21V149Z"
            fill={clay}
            stroke={ivory}
            strokeWidth="3"
          />
          <path
            d="M-15 93H15M-15 111H15M-15 132H15"
            stroke={ink}
            strokeDasharray="5 6"
            strokeWidth="10"
          />
          <path
            d="M-21 102H21M-21 121H21M0 76V66"
            stroke={ivory}
            strokeWidth="3"
          />
        </g>
      ))}
      <path d="M0 156H600V190H0Z" fill={peach} />
      <path d="M60 167H530M213 180H391" stroke={ivory} strokeWidth="3" />
      <Trees spots={[109, 126, 366, 380, 461, 557]} />
    </>
  );
}

const cities = new Map([
  ["75056", <Paris key="75056" />],
  ["69123", <Lyon key="69123" />],
  ["13055", <Marseille key="13055" />],
  ["31555", <Toulouse key="31555" />],
  ["06088", <Nice key="06088" />],
  ["44109", <Nantes key="44109" />],
  ["34172", <Montpellier key="34172" />],
  ["67482", <Strasbourg key="67482" />],
  ["33063", <Bordeaux key="33063" />],
  ["59350", <Lille key="59350" />],
]);

export default function City({ code }: { code: string }) {
  const id = useId();
  const scene = cities.get(code);

  if (!scene) return <Skyline />;
  const coast = code === "06088" || code === "13055";
  const ground = code === "59350" || code === "34172";

  return (
    <svg
      className="absolute right-0 bottom-0 h-full w-auto max-w-full"
      aria-hidden="true"
      viewBox="0 0 600 190"
      preserveAspectRatio="xMaxYMax meet"
    >
      <defs>
        <linearGradient id={id + "sky"} x2="0" y2="1">
          <stop stopColor="var(--color-atlas-soft)" />
          <stop offset="1" stopColor={coast ? blue : stone} />
        </linearGradient>
        <linearGradient id={id + "fade"}>
          <stop stopColor="var(--color-atlas-soft)" />
          <stop
            offset="1"
            stopColor="var(--color-atlas-soft)"
            stopOpacity="0"
          />
        </linearGradient>
      </defs>
      <rect width="600" height="190" fill={"url(#" + id + "sky)"} />
      <circle cx={coast ? 236 : 392} cy="91" r="67" fill={peach} />
      <path
        d="M75 72H184Q172 64 155 68Q134 42 110 64Q88 62 75 72M436 52H567Q562 46 540 46Q513 20 486 46Q459 41 436 52"
        fill={ivory}
        opacity=".82"
      />
      <path
        d="M0 99L48 122L120 85L145 87L175 105L266 86L400 110L494 79L554 102L600 82V174H0"
        fill={coast ? sea : peach}
        opacity=".65"
      />
      <rect
        y="154"
        width="600"
        height="36"
        fill={ground ? peach : coast ? sea : blue}
      />
      {scene}
      {!ground && (
        <path
          d="M15 185H65M124 176H147M200 182H249M260 185H360M359 175H410M445 184H508M542 176H584"
          fill="none"
          stroke={ivory}
          strokeWidth="2.5"
          strokeLinecap="round"
        />
      )}
      <path
        d="M153 43q7 -2 12 4q2 -7 10 -7M187 26q6 0 9 4q2 -5 7 -5M203 47q4 -1 8 3q2 -5 8 -5"
        fill="none"
        stroke={ink}
        strokeWidth="2"
        strokeLinecap="round"
      />
      <rect width="141" height="190" fill={"url(#" + id + "fade)"} />
    </svg>
  );
}
