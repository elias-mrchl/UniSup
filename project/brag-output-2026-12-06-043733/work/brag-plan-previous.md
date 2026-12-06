# UniSup · brag plan (brag-slim)

**Format:** 1920×1080, 30 fps, 35 s (set by the user's `--duration 35`). **Tone:** default (punchy, clean), soft dips between scenes. **Language:** French only, on screen and in the share copy.

## Rubric
- **What is it?** A French/European guidance app that matches a student to universities across 32 countries (10,839 institutions) from a few answers.
- **Who is it for?** High-school students choosing where to study (Parcoursup and beyond), and their parents.
- **What sets it apart?** Answers by swiping cards, real Parcoursup figures (tuition, admission rate, estimated min. grade), a list and map search, and an AI tutor.
- **Most striking claim:** "Le Tinder des universités": you swipe right on what you want.
- **Visual hook:** a swipe card flying off to the right with the "Choisir" stamp.
- **Real UI shown:** landing page, onboarding swipe cards, ranked results, the Université de Lille sheet, Explore (list + map), the tutor. All of it is real markup captured from `/dev/demo` in French.
- **Share line:** "UniSup, le Tinder des universités : 6 swipes, et les vraies écoles qui te correspondent."

## Data and honesty
- Figures come from the app and its database: 32 countries and 10,839 institutions (`/api/countries`), 474 matches, Université de Lille at 170 €/an, 67,8 %, 11,8/20, 16 schools in Lille for CS/AI.
- The persona "Camille Martin" is fictional. No real user data, emails or keys are shown, and the footer (which has a contact email) is left out.
- The tutor runs without an AI key on this server, so its answer is the app's sample answer. The "not configured" notice is hidden and its English labels are shown in French. Numbers use French formatting (the app currently prints "€170" and "67.8%").
- The hook was changed from "24 pays" to the verified "32 pays · 10 839 établissements".

## Music
128 BPM would put cuts off the 0.5 s grid, so the track is **120 BPM** (beat = 0.5 s), 4/4, A minor: Am – F – C – G, one chord per bar. Every scene cut and swipe lands on a beat. Kick on each beat, closed hat on the offbeats, a soft clap on beats 2 and 4 from the title slide on, a sub bass on the root in eighths, and a warm pad. Effects are tuned and quiet: a filtered noise swoosh on each swipe, a riser into the title slide, a soft low hit on "Le Tinder des universités.", and soft ticks on the map pins. The track fades out over the last 1.5 s.

## Storyboard (sum = 35.0 s)
| # | Time | Scene | On screen | Motion / SFX |
|---|---|---|---|---|
| 1 | 0.0–3.0 | Hook | "32 PAYS." / "10 839 ÉTABLISSEMENTS." / "Par où commencer ?" on the app's hero grid | lines land on beats 0, 0.5 and 1.5; slow push |
| 2 | 3.0–7.0 | Landing | real header and hero: "Construisez votre avenir avec UniSup", "Orientation en Europe · 24 langues", "10 800+" | slow camera push 1.0→1.08; riser from 6.0 |
| 3 | 7.0–10.0 | Title slide | **"LE TINDER DES UNIVERSITÉS."** ("universités" in blue), then "Glisser à droite pour choisir · à gauche pour passer" and the app's ✕ / ✓ buttons | words slam in on 8ths, low hit at 7.0, ✓ pulses on beats |
| 4 | 10.0–15.0 | Swipe | real swipe screens: "Même région (< 150 km)" → "Informatique, Data & IA" → "Bon (≈ 13–15,9 / 20)", counter "Question 3 sur 6"; caption "6 QUESTIONS. 30 SECONDES." | cards fly right at 11.0, 12.5 and 14.0 with the "Choisir" stamp; swoosh on each |
| 5 | 15.0–19.5 | Results | "Meilleures universités pour vous", "Classées parmi 474 résultats…", cards 1–n with their admission rates | cards slide in staggered; #1 gets the accent border |
| 6 | 19.5–24.5 | School sheet | Université de Lille popup, figures counting up: 170 € · 67,8 % · 11,8/20; caption "LES VRAIS CHIFFRES PARCOURSUP, PAS DES PROMESSES." | popup scales in; count-up over 1 s |
| 7 | 24.5–28.5 | Explore | "Explorer les universités", Lille · Informatique, Data & IA · France; loader "Recherche…" → "Sélection des écoles autour de Lille…" → "Traitement des résultats…"; then "16 établissements", list and map | loader steps on beats; rows stagger in; pins drop with soft ticks |
| 8 | 28.5–32.0 | AI tutor | "Tuteur d'Orientation IA", the question typed out, then the answer rows (métier visé, salaire de départ estimé, entreprises qui recrutent) | typing 28.6–29.9; rows from 30.2 |
| 9 | 32.0–35.0 | Close | UNISUP logo, "Trouve ton université. En Europe.", "unisup · démo : /dev/demo" | lines land on beats; music fades out |

Transitions dip through the background (old scene out over 0.15 s, new scene in over 0.2 s), so two busy layouts are never shown at once.
