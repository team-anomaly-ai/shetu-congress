# Shetu design rules (read before any UI, slide or video work)

These rules apply to every Shetu project: the Software Engineering Lab app, the AI Builders Congress app, the Aethermind app, and their decks and videos. The goal is a product that looks designed for its subject, not assembled from a template. If a rule here conflicts with a habit, the rule wins.

## Brand

- Colours: crimson `#BF092F` (accent), paper `#F8F4EC` (ground), ink `#222023` (text), rose `#F2B8C3` (pale tint), white surfaces. Status colours: green `#2F7A4D` on `#E2F0E6`, amber `#8A5D0E` on `#FBF0D9`, crimson on `#FBE7EB`.
- Type: Plus Jakarta Sans for everything; Hind Siliguri only for Bangla text. No third face, no monospace outside real code.
- Light theme only. No emoji anywhere.
- The mark is the arch (the bridge, সেতু). Use the drawn mark, never a letter in a box.

## What the 14 December redesign changed in the Shetu app

The team chose these for the app. Where they differ from the table below, they win, for the app only:

- Panels may carry a tinted header (blue for messages, rose for decisions, green for rules).
- The overview's summary figures and the sidebar use drawn illustrations from the team's prototype.
- The current page in the sidebar has a cream highlight.

Everything else in the table still holds.

## Banned (these read as AI-made)

| Do not | Do instead |
|---|---|
| **Pill or capsule shapes** (border-radius 999px) for status, tags, counts, notices or "label chips" | A rectangular tag with **4px** corners and a 1px border, or a **6px dot followed by plain text** in ink. Notices are a full-width strip or a line of text, never a floating capsule |
| Pill navigation, pill buttons | Buttons with **6px** corners, flat fill. Navigation: plain text items; the active one gets ink text and a 2px crimson bar on its left edge |
| Numbered circles (1, 2, 3 in a dot), "Step 2 of 6", 01 / 02 / 03 | Order shown by position and words. A real ordered list if the order matters |
| Tiny uppercase letter-spaced labels (eyebrows, table headers in caps) | Sentence case at 13px or more, in the muted colour |
| A coloured or highlighted "accent word" inside a headline | One colour per headline. The words carry the emphasis |
| Shadows on cards at rest, glows, gradients, glass or blur | Flat surfaces. Separate them with a 1px `#E2D8C7` line or one step of background tone. A shadow only on what truly floats (a dialog, a menu) |
| Icons in tinted squares or circles; rows of identical icon cards | Plain content: the real numbers, the real names, the real interface |
| Generic words: "Items", "Records", "Status", "Welcome back", "Seamless", "Empower" | The words of the trade: "Needs your approval", "Back on 10 May", "Signing limit 10 lakh" |
| Invented business statistics, fake logos, fake quotes | Real sourced figures, labelled; synthetic demo data labelled as synthetic |

One exception, chosen by the team leader on 14 December: the sign-in panel has a sunset gradient and a soft halo round the sun (`components/sign-in-scene.tsx`). It is a picture, not a surface. Cards and controls stay flat.

## Do

- **Colour goes on meaning, not chrome.** Crimson marks what needs a decision (a failing rule, a locked approval, the one primary action). Most of the screen is ink on white and paper.
- **One primary button per screen**, filled crimson. Everything else is a plain or outlined button.
- **Every screen has one title** (an `h1`, about 24px, a noun: "Cover plan", "Tahmina's Role Map") and a one-line grey sentence about the data, not about the interface.
- **Tables are rules and alignment:** no zebra stripes, no header bands, numbers right-aligned.
- **People are themselves:** initials on a pale tint of their own colour; their real role and limits next to their name.
- **States are honest:** an empty list keeps its frame and says what will appear; a refused AI answer says so plainly.
- **Show the product, large.** On slides and in videos, show real screens big and cropped with intent, not small thumbnails in a grid of boxes.

## Slides and video

- One idea per slide, stated in the headline (two lines at most), with the proof under it: a large real screen, a sourced number, or a table.
- No eyebrow labels over titles, no pill tags, no rows of identical boxes, no highlighted accent word.
- Sources in small grey type at the foot of the slide they support.

## Checking

Before calling a screen done: take a screenshot at 1440 and 390 px wide and look for any of the banned items above. Search the CSS for `999px`, `border-radius: 9999`, `rounded-full`, `letter-spacing` on uppercase text, `box-shadow` on cards, and `gradient`.
