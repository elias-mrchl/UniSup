"""Assemble the video page from the captured UniSup markup (French) and the app's own CSS."""
import json
import re
from pathlib import Path

W = Path(__file__).parent
S = W / "snap"


def snap(name):
    return (S / f"{name}.html").read_text()


header = snap("header")
landing = snap("landing")
q_distance = snap("q_distance")
q_fields = snap("q_fields")
q_grade = snap("q_grade")

# The captures come from the shortened guided flow (6 questions, answers pre-filled). Show what a
# real student sees in the normal onboarding with Camille's answers: 22 questions, these three at
# positions 3, 5 and 7, progress = questions before / total, nothing selected yet.
import re as _re
def real_card(html, n, pct_old, pct_new):
    html = html.replace(f"Question {n[0]} sur 6", f"Question {n[1]} sur 22")
    html = html.replace(f">{pct_old}%<", f">{pct_new}%<").replace(f"width:{pct_old}%", f"width:{pct_new}%")
    html = _re.sub(r'<span class="ob-swipe-selected-count tabular">[^<]*</span>', "", html)
    return html.replace(" is-selected-state", "")
q_distance = real_card(q_distance, (3, 3), 50, 9)
q_grade = real_card(q_grade, (5, 5), 83, 18)
q_fields = real_card(q_fields, (4, 7), 67, 27)
for _h in (q_distance, q_grade, q_fields):
    assert "sur 6" not in _h and "sélectionné" not in _h and "is-selected-state" not in _h
matches = snap("matches")
modal = snap("modal_new")
explore = snap("explore_plain")
loading = re.search(r'<div class="lookup-loading".*?</div></div>', snap("explore_loading"), re.S).group(0)

slot = snap("sponsor_slot")
slot = slot.replace("Université d'Artois - Site de Lens", "Votre établissement ici")
slot = slot.replace("Lens, France · Université publique", "Hauts-de-France · Informatique, Data &amp; IA")
slot = re.sub(r'<span class="sponsor-card-side">.*?</span></span>', "", slot, flags=re.S)
assert "Votre établissement ici" in slot and "Artois" not in slot, "placeholder swap failed"
matches_sponsored = matches.replace('<ol class="sug-cards">', slot + '<ol class="sug-cards">', 1)
assert slot in matches_sponsored

panel_plans, panel_checkout, panel_active = snap("panel_plans"), snap("panel_checkout"), snap("panel_active")

# Each capture numbered its star gradients from 1, so the same ids repeat across scenes and a star
# would take its fill from a hidden copy: give every capture its own prefix.
def own_ids(html, prefix):
    return html.replace("sponsor-star-", f"sponsor-star-{prefix}-")

matches_sponsored = own_ids(matches_sponsored, "slot")
panel_plans, panel_checkout, panel_active = own_ids(panel_plans, "p1"), own_ids(panel_checkout, "p2"), own_ids(panel_active, "p3")

# The tutor page: same layout, labels and the sample answer shown in French, without the
# "tutor not configured" notice and without the raw criteria codes.
tutor = snap("tutor_answer")
tutor = tutor.replace("Target Profession (optional)", "Métier visé (facultatif)")
tutor = tutor.replace("Your question or academic profile", "Votre question ou votre profil")
tutor = re.sub(r'placeholder="[^"]*"', 'placeholder=""', tutor)
tutor = re.sub(r'<div class="alert alert-info"[^>]*>.*?</div>', "", tutor, flags=re.S)
tutor = tutor.replace("<span>Target Career</span>", "<span>Métier visé</span>")
tutor = tutor.replace("<span>Expected Start Salary</span>", "<span>Salaire de départ estimé</span>")
tutor = tutor.replace("€44000/yr", "44 000 €/an")
tutor = tutor.replace("<span>Sample Hiring Companies</span>", "<span>Entreprises qui recrutent</span>")
tutor = re.sub(r"<li><span>Recommended Criteria</span>.*?</li>", "", tutor, flags=re.S)
tutor = tutor.replace('<div class="panel" style="margin-top:20px;">', '<div class="panel tutor-answer" style="margin-top:20px;">')

# Popup figures in French number format (the app prints "€170" and "67.8%")
modal = modal.replace(">€170<", ">170 €<").replace(">67.8%<", ">67,8 %<").replace(">11.8/20<", ">11,8/20<")
# Results cards: French format for the money and distances shown
matches = re.sub(r">(~?)€(\d[\d,\u00a0\u202f ]*)<", lambda m: ">" + m.group(1) + m.group(2).replace(",", "\u202f") + "\u00a0€<", matches)
matches = re.sub(r"(\d+)\.(\d) km", r"\1,\2 km", matches)
explore = re.sub(r">(~?)€(\d[\d,\u00a0\u202f ]*)<", lambda m: ">" + m.group(1) + m.group(2).replace(",", "\u202f") + "\u00a0€<", explore)

mapinfo = json.loads((S / "map_full.json").read_text())
uniq = []
for x, y in mapinfo["pins"]:
    if [x, y] not in uniq:
        uniq.append([x, y])
MAP_SHIFT = (mapinfo["rect"]["height"] - 884) / 2  # the map is 884 px tall at a 1080 px viewport

brand_link = re.search(r'<a [^>]*class="brand-link".*?</a>', header, re.S).group(0)

html = f"""<!DOCTYPE html>
<html lang="fr" data-theme="dark" style="color-scheme:dark">
<head>
<meta charset="UTF-8">
<link href="https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@62..125,100..900&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/css/base.css">
<link rel="stylesheet" href="/css/theme.css">
<link rel="stylesheet" href="/css/school.css">
<link rel="stylesheet" href="/css/brand.css">
<style>
  *, *::before, *::after {{ animation: none !important; transition: none !important; }}
  html, body {{ margin: 0; width: 1920px; height: 1080px; overflow: hidden; background: var(--bg-canvas); }}
  .scene {{ position: absolute; inset: 0; overflow: hidden; display: none; background: var(--bg-canvas); }}
  .cam {{ position: absolute; inset: 0; transform-origin: 50% 0; }}
  .cam .site-header {{ position: relative; top: auto; }}
  .cam main {{ display: block; }}
  .cap {{
    position: absolute; left: 120px; bottom: 96px; z-index: 50;
    padding: 22px 30px; background: var(--bg-surface); border: 1px solid var(--border-strong);
    font-family: var(--font-display, var(--font-sans)); font-stretch: 112%; font-weight: 800;
    font-size: 46px; line-height: 1.05; letter-spacing: 0.01em; text-transform: uppercase; color: var(--ink-primary);
  }}
  .cap .b {{ color: var(--accent-ink); }}
  .big {{
    font-family: var(--font-display, var(--font-sans)); font-stretch: 112%; font-weight: 800;
    text-transform: uppercase; letter-spacing: 0.01em; line-height: 0.98; color: var(--ink-primary); margin: 0;
  }}
  .blue {{ color: var(--accent-ink); }}
  .center-stack {{ position: absolute; inset: 0; display: flex; flex-direction: column; justify-content: center; padding: 0 160px; }}
  .bgrid {{ position: absolute; inset: 0; }}
  .word {{ display: inline-block; }}
  .sub {{ font-size: 34px; color: var(--ink-secondary); margin-top: 34px; font-weight: 500; }}
  #s-title .ob-swipe-controls {{ justify-content: flex-start; margin-top: 44px; gap: 28px; }}
  #s-title .ob-swipe-btn {{ transform-origin: center; }}
  .pin {{ position: absolute; width: 25px; height: 41px; background: url(/assets/marker-icon-2x.png) center / 25px 41px no-repeat; z-index: 5; }}
  .lookup-map {{ position: relative; overflow: hidden; background: #1b1b1b; }}
  .lookup-map > img.mapimg {{ position: absolute; left: 0; top: -{MAP_SHIFT}px; width: 467px; height: auto; }}
  #s-close .brand-link {{ transform-origin: left center; }}
  .typing-caret {{ display: inline-block; width: 2px; height: 1.1em; background: var(--ink-primary); vertical-align: -0.15em; margin-left: 1px; }}
  .hero h1 .w > span {{ transform: none !important; }}
  .hero h1::after {{ transform: none !important; }}
  .atlas-pin {{ opacity: 1 !important; }}
  .atlas-route {{ stroke-dashoffset: 0 !important; }}
  [data-reveal] {{ opacity: 1 !important; transform: none !important; }}
  #cap-swipe {{ left: 64px; bottom: auto; top: 470px; font-size: 40px; }}
  #cap-sheet {{ left: 110px; bottom: auto; top: 450px; font-size: 50px; }}
  #cap-schools {{ left: 64px; bottom: auto; top: 430px; font-size: 48px; }}
  #pn-1 .container, #pn-2 .container, #pn-3 .container {{ max-width: 980px; }}
  footer, .site-footer {{ display: none !important; }}
</style>
</head>
<body>
<div id="stage">

<section class="scene" id="s-hook">
  <svg class="bgrid" width="1920" height="1080" aria-hidden="true"><defs><pattern id="g1" width="120" height="120" patternUnits="userSpaceOnUse"><path d="M120 0H0V120" fill="none" stroke="#1f2329" stroke-width="1"/></pattern></defs><rect width="1920" height="1080" fill="url(#g1)"/></svg>
  <div class="center-stack" id="hook-stack">
    <p class="big" id="hook-1" style="font-size:150px">32 pays.</p>
    <p class="big" id="hook-2" style="font-size:150px">10 839 <span class="blue">établissements.</span></p>
    <p class="sub" id="hook-3" style="font-size:54px;color:var(--ink-primary);font-weight:600;margin-top:44px">Par où commencer ?</p>
  </div>
</section>

<section class="scene" id="s-landing"><div class="cam" id="cam-landing">{header}<main>{landing}</main></div></section>

<section class="scene" id="s-title">
  <svg class="bgrid" width="1920" height="1080" aria-hidden="true"><defs><pattern id="g2" width="120" height="120" patternUnits="userSpaceOnUse"><path d="M120 0H0V120" fill="none" stroke="#1f2329" stroke-width="1"/></pattern></defs><rect width="1920" height="1080" fill="url(#g2)"/></svg>
  <div class="center-stack">
    <h1 class="big" style="font-size:168px">
      <span class="word" id="tw-1">Le</span> <span class="word" id="tw-2">Tinder</span><br>
      <span class="word" id="tw-3">des</span> <span class="word blue" id="tw-4">universités.</span>
    </h1>
    <p class="sub" id="title-sub">Glisser à droite pour choisir · à gauche pour passer</p>
    <div class="ob-swipe-controls" id="title-btns">
      <button class="ob-swipe-btn pass" type="button"><svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"></line><line x1="6" y1="6" x2="18" y2="18"></line></svg></button>
      <button class="ob-swipe-btn keep" id="title-keep" type="button"><svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"></polyline></svg></button>
    </div>
  </div>
</section>

<section class="scene" id="s-swipe">
  <div class="cam" id="sw-1">{header}<main>{q_distance}</main></div>
  <div class="cam" id="sw-2">{header}<main>{q_grade}</main></div>
  <div class="cam" id="sw-3">{header}<main>{q_fields}</main></div>
  <div class="cap" id="cap-swipe">22 questions.<br><span class="b">Un swipe par réponse.</span></div>
</section>

<section class="scene" id="s-results"><div class="cam" id="cam-results">{header}<main>{matches}</main></div></section>

<section class="scene" id="s-sheet">
  <div class="cam" id="cam-sheet">{header}<main>{matches}</main>{modal}</div>
  <div class="cap" id="cap-sheet">Les vrais chiffres.<br><span class="b">Le bon contact.</span></div>
</section>

<section class="scene" id="s-schools">
  <div class="cam" id="cam-slot">{header}<main>{matches_sponsored}</main></div>
  <div class="cam" id="pn-1">{header}<main>{panel_plans}</main></div>
  <div class="cam" id="pn-2">{header}<main>{panel_checkout}</main></div>
  <div class="cam" id="pn-3">{header}<main>{panel_active}</main></div>
  <div class="cap" id="cap-schools">Écoles&#8239;: soyez vues<br>par les <span class="b">bons élèves.</span></div>
</section>

<section class="scene" id="s-explore"><div class="cam" id="cam-explore">{header}<main>{explore}</main></div></section>

<section class="scene" id="s-tutor"><div class="cam" id="cam-tutor">{header}<main>{tutor}</main></div></section>

<section class="scene" id="s-close">
  <svg class="bgrid" width="1920" height="1080" aria-hidden="true"><defs><pattern id="g3" width="120" height="120" patternUnits="userSpaceOnUse"><path d="M120 0H0V120" fill="none" stroke="#1f2329" stroke-width="1"/></pattern></defs><rect width="1920" height="1080" fill="url(#g3)"/></svg>
  <div class="center-stack">
    <div id="close-logo" style="transform:scale(3.2);transform-origin:left center;width:max-content;margin-bottom:90px">{brand_link}</div>
    <p class="big" id="close-1" style="font-size:112px">Trouve ton université.</p>
    <p class="big blue" id="close-2" style="font-size:112px">En Europe.</p>
    <p class="sub" id="close-3" style="font-size:36px;margin-top:40px">unisup</p>
  </div>
</section>

</div>
<script>
const PINS = {json.dumps(uniq)};
const MAP_SHIFT = {MAP_SHIFT};
const LOADER_HTML = {json.dumps(loading)};
</script>
<script src="/scene.js"></script>
</body>
</html>
"""
# Nothing in the video may read as a demo or a mock-up
visible = re.sub(r"<script.*?</script>|<style.*?</style>|<[^>]+>", " ", html, flags=re.S)
bad = re.findall(r"\b(d[ée]mo|demo|exemple|aper[çc]u|preview|simul[ée]e?s?|test)\b", visible, flags=re.I)
assert not bad, f"demo wording left in the video: {set(bad)}"
assert "@" not in visible, "an email address is visible"
(W / "site" / "index.html").write_text(html)
print("written", len(html))
