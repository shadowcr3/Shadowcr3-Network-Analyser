# Theme: Graphite & Oxide Red

A restrained, dark, industrial workstation look: deep graphite surfaces with warm undertones, warm
neutral type, muted technical visuals and a controlled oxide-red accent.
*Built to Produce. Designed to Protect.*

## Where the colours live

| Layer | File | Role |
|---|---|---|
| Tokens (single source of truth) | `src/shadowcr3_na/branding.py` | Every hex value in the specification, by name |
| Theme dictionaries and stylesheet | `src/shadowcr3_na/gui/theme.py` | `DARK` (from the tokens) and `LIGHT`; one stylesheet built from either; `theme.current()` for painted widgets |
| Custom-painted widgets | `src/shadowcr3_na/gui/widgets.py`, `overlays.py`, `pages/map_view.py` | Read `theme.current()` or the tokens, never a literal |
| PDF reports | `src/shadowcr3_na/reports/brand.py` (from `branding.py`) | Graphite header band, oxide accent, light print body |

`tests/test_theme.py` enforces this: the tokens equal the specification, no module outside
`branding.py` and `theme.py` spells a hex colour, and no gradient or old-palette colour remains.

## How the specification is applied

| Area | Result |
|---|---|
| Sidebar | `#151513`; default text `#B0AAA4`, active `#EAE6E3` on `#38201E` with a `#B65D50` indicator; hover `#272724`; icons `#85817C`, active `#C98276` |
| Buttons | **Primary**: dark interior `#1B1B19`, `#B65D50` outline, hover `#272724` with `#C98276`, pressed `#38201E`. **Secondary**: `#272724`, `#B0AAA4` text, `#3B3734` border. **Destructive**: `#D65B57` text, `#75443D` border (chosen automatically for Delete/Remove). Disabled and focus (`#C98276` ring) states included. No solid red buttons |
| Cards, inputs, tables | Card `#1B1B19`, input `#171715` with `#C98276` focus border, table header `#272724`, row borders `#302D29`, hover `#272724`, selected `#38201E` |
| Network map | Canvas `#10110F`; nodes neutral `#9A938B`; router `#A99A85`; selected `#C98276`; links `#55514B`; active links `#C98276`; suspicious `#D6A052`. Red marks only selection and activity |
| Status | Critical `#D65B57`, warning `#D6A052`, info `#7D9BA5`, success `#78A886`, drawn as quiet outlined pills |
| Notifications | `#272724` card, `#3B3734` border, small `#B65D50` unread marker; sidebar badges are outlined, not filled red |
| Charts | Series, background, grid and axis tokens are defined (`branding.SERIES`, `CHART_*`); the app has no chart today, so nothing renders them yet |
| PDF reports | Graphite `#191917` header band, oxide accent, **light print pages** (the specification allows this for print readability); status colours use darker print-safe variants |

Removed because the specification forbids them: every gradient, glow, drop-shadow halo, radar sweep,
corner-bracket ornament, aurora hairline and the star field. Animations stay (page dissolve, pop-in,
count-up, hover colour changes, toasts) but are flat and short.

## Light theme

Not part of the specification, so it is a faithful variant: the same identity on warm paper
(`#F2EFEC` background, white cards, `#1F1D1B` text, `#B65D50` accent). The sidebar, header band and map
stay graphite in both themes so the brand reads the same.

## Accessibility (measured)

| Pair | Contrast |
|---|---|
| Primary text `#EAE6E3` on background / card | 15.2 / 13.9 : 1 |
| Secondary text `#B0AAA4` on card / raised | 7.5 / 6.5 : 1 |
| Accent text `#E8B0A6` on selected `#38201E` | 8.0 : 1 |
| Critical / warning / info / success on card | 4.5 / 7.4 / 5.8 / 6.4 : 1 |
| Muted text `#85817C` on card | **4.46 : 1**, just under the 4.5 AA mark. It is the specification's value and is used only for metadata and captions |
| Accent `#B65D50` outline on card | 3.8 : 1 (outlines and indicators need 3 : 1) |

## Red budget

Strongly red pixels (a hue clearly redder than green and blue) measured on the recorded screens:
0.3% to 0.6%. Adding the dark red-brown tint of selected rows and the pink accent text it is still
well below the 5-10% ceiling. `test_red_stays_within_the_ten_percent_budget` guards the upper bound.

## Changing the theme

Edit values in `branding.py` (and `LIGHT` in `theme.py` for the light variant). Nothing else needs touching.
