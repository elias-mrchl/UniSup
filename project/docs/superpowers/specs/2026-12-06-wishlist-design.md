# Wishlist ("Ma liste") — short design

## Intent
Students save the universities they want to apply to while browsing, then find them all on one page,
separate from the account settings. A private list: no school sees it, nothing is sent anywhere.

## Goals
- One tap to save or unsave a university from where students meet schools: the onboarding result
  cards, the Explore result lists and the university sheet (modal).
- A page `/wishlist` ("Ma liste" / "My list") with each saved school and its real figures (city,
  country, fees per year, admission rate when known), "Voir la fiche" (opens the sheet) and "Retirer".
- Saved on the account (works across devices). Any of the 10,839 institutions can be saved.
- All new text in the 24 languages.

## Non-goals / anti-goals
- No application status, deadlines or notes (approach B, possible later: the table leaves room for
  a `status` column).
- No several named lists (approach C).
- Not the existing "applications" flow: saving never contacts a school or shares anything with it.
- No star icon: the aquamarine star means "sponsored". The save control is a bookmark.

## Approaches
- **A. One simple list (chosen).** Fastest, clearest in a demo, matches "universities they want to
  apply to".
- B. List + application status. More useful in application season, more to build and explain.
- C. Several named lists. Every save becomes "which list?", which kills one-tap saving.

## Design
- **Data:** table `wishlist (user_id, university_id, created_at, UNIQUE(user_id, university_id))`,
  cascade on user/university delete. Cap 200 schools per student.
- **API** (signed-in students): `GET /api/wishlist` (saved schools, newest first, with the fields the
  page shows), `POST /api/wishlist` `{university_id}` (idempotent), `DELETE /api/wishlist/<id>`.
  Unknown university → 404. Not signed in → 401.
- **Client:** the saved ids are loaded once after sign-in and kept in memory, so every card shows
  the right state without extra requests. Toggling updates the button at once and rolls back if the
  request fails.
- **Signed out:** the save button is shown; pressing it explains that saving needs an account and
  offers "Créer un compte".
- **Menu:** "Ma liste" link with the saved count, visible when signed in.
- **Empty page:** one line on how to save + a button to Explore.

## Left to the builder
Exact placement of the button on each card, wording of the empty state, tests (service + API).
