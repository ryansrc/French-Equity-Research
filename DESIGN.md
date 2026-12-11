# Design

<!-- impeccable:design-schema 1 -->

## World

Name: Bourse data room (French financial press / stock-exchange data room — restrained, typographic, data-first; not a terminal or instrument costume).

Audience scene: individual investor, daily morning routine, verifying coverage and collection health at a glance on localhost.

First surface (Dashboard) must prove: "how many companies are tracked, in which markets/sectors, is collection healthy?" — answerable in one viewport without scrolling or clicking.

## Type

Workhorse UI face, system stack: `ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, "Noto Sans", sans-serif`; mono `ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", monospace` reserved for data/measurement only.

## Palette (Restrained strategy)

Neutrals tinted from the world plus one committed accent. Color does real jobs: committed palette for shell, state colours doing meaning work, data series where present.

| Role | HSL | Use |
|---|---|---|
| --background | 45 20% 97% | warm near-white ground (oatmeal paper) |
| --foreground | 220 30% 12% | deep slate text |
| --card | 0 0% 100% | white panels |
| --card-foreground | 220 30% 12% | |
| --primary | 215 55% 42% | committed accent blue (shell + one signature element) |
| --primary-foreground | 0 0% 100% | text on primary |
| --secondary | 220 20% 94% | secondary surfaces |
| --secondary-foreground | 220 30% 15% | |
| --muted | 220 20% 90% | muted ground |
| --muted-foreground | 220 15% 45% | secondary text |
| --accent | 215 55% 42% | accent blue, same as primary |
| --accent-foreground | 0 0% 100% | |
| --destructive | 0 75% 50% | critical state |
| --destructive-foreground | 0 0% 100% | |
| --border | 220 25% 88% | subtle borders |
| --input | 220 25% 88% | |
| --ring | 215 55% 42% | focus ring |
| --radius | 0.5rem | |

State colours (sit on top of palette where they carry meaning):
- healthy: 140 60% 45% (green)
- degraded: 35 80% 55% (amber)
- critical: 0 75% 50% (red)

## Density

Medium-high data density. Tables over charts; scannable rows; state dots for ingestion health.

## Signature move

Collection health drawn as a horizontal timeline ribbon (transit-map style): ingestion runs over time with state dots, onset marked when something changed. Lives in the ingestion-health area; never substitutes for the shell or tables.

## Composition rules (Operate mode)

- Shell first, then work areas; data the visitor reads first and its states.
- Expression never obscures task, state, familiar affordance.
- Controls are standard web controls; no terminal/instrument costume.
- More space above a heading than below it; body measure 65–75ch; tracking floor -0.04em.
- Shadows carry offset + soft blur; no zero-offset halos, no gradient text, no glass/blur decoration, no one-sided borders.

## Source note

World derived from the audience's graphic world (French financial press, Bourse data room, annual reports), step 1 of new-work-world. concept-seed roll unavailable (launcher could not download engine, no network); direction confirmed via shape brief instead and recorded here at finish.
