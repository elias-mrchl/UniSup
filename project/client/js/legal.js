// Legal pages (/legal, /privacy, /terms, /cookies, /accessibility) and the footer year.
// Loaded after app.js, which shares what it can through window.UniSupApp.
(function () {
  const app = globalThis.UniSupApp;
  if (!app) return;
  const { api, el, navigate } = app;

  const CONTACT = "william.skipper@epitech.eu";
  const UPDATED = { en: "6 December 2026", fr: "6 décembre 2026" };

  // Content blocks: string = paragraph, array = bullet list, { h } = sub-heading.
  // Inline markers: [text](/route) for an internal link, [text](https://…) for an external one,
  // and {email} for the contact address.
  const PAGES = {
    "/legal": {
      en: {
        title: "Legal notice",
        body: [
          { h: "Publisher" },
          "UniSup is a student project built by the UniSup team at Epitech. It is not a company and does not sell anything.",
          "Contact: {email}",
          { h: "Independence" },
          "UniSup is not affiliated with Parcoursup, the French Ministry of Higher Education, or any of the universities and schools listed. School names and logos belong to their owners.",
          { h: "Accuracy" },
          "School information comes from public open data and may be out of date. Tuition, admission rates and admission chances are estimates. Always check with the school or on [Parcoursup](https://www.parcoursup.gouv.fr) before you apply.",
          { h: "Data sources and licences" },
          [
            "Universities: [OpenAlex](https://openalex.org) and [Wikidata](https://www.wikidata.org), CC0.",
            "Official list of institutions, public or private status and student numbers: [ETER, the European Tertiary Education Register](https://www.eter-project.com), CC BY 4.0. Data up to the 2020 academic year.",
            "Towns and coordinates: [GeoNames](https://www.geonames.org), CC BY 4.0.",
            "French programs and admission rates: [Parcoursup open data](https://data.enseignementsup-recherche.gouv.fr), Licence Ouverte 2.0.",
            "Map tiles: © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, ODbL.",
          ],
          { h: "Your data" },
          "How we handle your account and answers is described in the [privacy policy](/privacy).",
        ],
      },
      fr: {
        title: "Mentions légales",
        body: [
          { h: "Éditeur" },
          "UniSup est un projet étudiant réalisé par l'équipe UniSup à Epitech. Ce n'est pas une entreprise et rien n'y est vendu.",
          "Contact : {email}",
          { h: "Indépendance" },
          "UniSup n'est lié ni à Parcoursup, ni au ministère de l'Enseignement supérieur, ni aux universités et écoles présentées. Les noms et logos des écoles appartiennent à leurs propriétaires.",
          { h: "Exactitude" },
          "Les informations sur les écoles proviennent de données publiques ouvertes et peuvent être datées. Les frais, taux d'admission et chances d'admission sont des estimations. Vérifiez toujours auprès de l'école ou sur [Parcoursup](https://www.parcoursup.gouv.fr) avant de candidater.",
          { h: "Sources et licences" },
          [
            "Universités : [OpenAlex](https://openalex.org) et [Wikidata](https://www.wikidata.org), CC0.",
            "Liste officielle des établissements, statut public ou privé et nombre d'étudiants : [ETER, le registre européen de l'enseignement supérieur](https://www.eter-project.com), CC BY 4.0. Données jusqu'à l'année universitaire 2020.",
            "Villes et coordonnées : [GeoNames](https://www.geonames.org), CC BY 4.0.",
            "Formations françaises et taux d'admission : [données ouvertes Parcoursup](https://data.enseignementsup-recherche.gouv.fr), Licence Ouverte 2.0.",
            "Fonds de carte : © contributeurs [OpenStreetMap](https://www.openstreetmap.org/copyright), ODbL.",
          ],
          { h: "Vos données" },
          "La gestion de votre compte et de vos réponses est décrite dans la [politique de confidentialité](/privacy).",
        ],
      },
    },

    "/privacy": {
      en: {
        title: "Privacy policy",
        body: [
          "This page explains what UniSup stores about you, why, and how to remove it. Questions: {email}",
          { h: "What we store" },
          [
            "Your account: email address, name, and your password as a salted hash (we never store the password itself).",
            "Your profile: average grade, budget, home town and country, language, your onboarding answers and search preferences.",
            "Your AI tutor questions and the answers given, so the tutor can apply a fair-use limit.",
            "If you apply to or message a school through UniSup: the application, its status and your messages.",
            "A sign-in token that expires after 7 days.",
          ],
          "You can use Explore and the map without an account. Then we store nothing about you on our server.",
          { h: "Why" },
          "Only to run the service you asked for: matching schools to your answers, estimating your chances, and keeping you signed in (GDPR art. 6(1)(b)). When you apply to a school, that school sees your application and profile; you agree to this each time you apply (art. 6(1)(a)).",
          "No advertising, no analytics, no tracking, and we never sell or share your data with anyone else.",
          { h: "Other services your browser contacts" },
          [
            "Map tiles come from OpenStreetMap servers.",
            "The font comes from Google Fonts, and the map library from unpkg.com.",
            "When you ask the AI tutor, your question, target career and home country (never your name or email) are sent to OpenRouter or Google Gemini to write the answer.",
          ],
          "These services see your IP address when they deliver their content.",
          { h: "How long" },
          "Until you delete your account. Deleting it removes your profile, preferences, tutor history, applications and messages at once.",
          { h: "Your rights" },
          "You can see and edit your data in [Account](/account), and delete your account there. To get a copy of your data or ask anything else, write to {email}. If you think we got something wrong, you can complain to the [CNIL](https://www.cnil.fr).",
        ],
      },
      fr: {
        title: "Politique de confidentialité",
        body: [
          "Cette page explique ce qu'UniSup conserve sur vous, pourquoi, et comment le supprimer. Questions : {email}",
          { h: "Ce que nous conservons" },
          [
            "Votre compte : adresse e-mail, nom, et votre mot de passe sous forme d'empreinte salée (jamais le mot de passe lui-même).",
            "Votre profil : moyenne, budget, ville et pays d'origine, langue, vos réponses d'onboarding et préférences de recherche.",
            "Vos questions au tuteur IA et ses réponses, pour appliquer une limite d'usage raisonnable.",
            "Si vous candidatez ou écrivez à une école via UniSup : la candidature, son statut et vos messages.",
            "Un jeton de connexion qui expire au bout de 7 jours.",
          ],
          "Vous pouvez utiliser Explorer et la carte sans compte. Rien n'est alors conservé sur notre serveur.",
          { h: "Pourquoi" },
          "Uniquement pour faire fonctionner le service demandé : vous proposer des écoles, estimer vos chances et garder votre session ouverte (RGPD art. 6(1)(b)). Quand vous candidatez, l'école voit votre candidature et votre profil ; vous l'acceptez à chaque candidature (art. 6(1)(a)).",
          "Pas de publicité, pas de statistiques de visite, pas de pistage, et vos données ne sont jamais vendues ni transmises à d'autres.",
          { h: "Services tiers contactés par votre navigateur" },
          [
            "Les fonds de carte viennent des serveurs OpenStreetMap.",
            "La police vient de Google Fonts, et la bibliothèque de carte d'unpkg.com.",
            "Quand vous interrogez le tuteur IA, votre question, le métier visé et votre pays (jamais votre nom ni votre e-mail) sont envoyés à OpenRouter ou Google Gemini pour rédiger la réponse.",
          ],
          "Ces services voient votre adresse IP lorsqu'ils fournissent leur contenu.",
          { h: "Durée de conservation" },
          "Jusqu'à la suppression de votre compte. La suppression efface d'un coup votre profil, vos préférences, l'historique du tuteur, vos candidatures et vos messages.",
          { h: "Vos droits" },
          "Vous pouvez consulter et modifier vos données dans [Compte](/account), et y supprimer votre compte. Pour obtenir une copie de vos données ou pour toute autre demande, écrivez à {email}. Vous pouvez aussi saisir la [CNIL](https://www.cnil.fr).",
        ],
      },
    },

    "/terms": {
      en: {
        title: "Terms of use",
        body: [
          { h: "The service" },
          "UniSup helps you find and compare universities in France and Europe. It is free, and you can use most of it without an account.",
          { h: "Estimates, not promises" },
          "Fit scores, admission chances, tuition and costs are estimates built from public data. They do not guarantee a place, and the final word always belongs to the school. The AI tutor can be wrong: check anything important with the school.",
          { h: "Your account" },
          "Keep your password to yourself and give correct information. You can delete your account at any time in [Account](/account).",
          { h: "Messages to schools" },
          "Be respectful and only contact schools about your studies. Schools see your profile when you write to them.",
          { h: "Changes" },
          "The site can change or stop at any time; it is a student project. If these terms change, the date below changes too.",
          { h: "Law" },
          "These terms are governed by French law. Questions: {email}",
        ],
      },
      fr: {
        title: "Conditions d'utilisation",
        body: [
          { h: "Le service" },
          "UniSup vous aide à trouver et comparer des universités en France et en Europe. Il est gratuit, et la plupart des pages s'utilisent sans compte.",
          { h: "Des estimations, pas des promesses" },
          "Les scores de correspondance, chances d'admission, frais et coûts sont des estimations tirées de données publiques. Ils ne garantissent pas une place : la décision revient toujours à l'école. Le tuteur IA peut se tromper : vérifiez tout point important auprès de l'école.",
          { h: "Votre compte" },
          "Gardez votre mot de passe pour vous et donnez des informations exactes. Vous pouvez supprimer votre compte à tout moment dans [Compte](/account).",
          { h: "Messages aux écoles" },
          "Restez respectueux et n'écrivez aux écoles que pour vos études. L'école voit votre profil quand vous lui écrivez.",
          { h: "Évolutions" },
          "Le site peut changer ou s'arrêter à tout moment : c'est un projet étudiant. Si ces conditions changent, la date ci-dessous change aussi.",
          { h: "Droit applicable" },
          "Ces conditions relèvent du droit français. Questions : {email}",
        ],
      },
    },

    "/cookies": {
      en: {
        title: "Cookies and storage",
        body: [
          "UniSup sets no cookies and uses no trackers, so there is no consent banner. To remember a few things, it keeps small values in your browser's local storage:",
          [
            "unisup_token: keeps you signed in (expires after 7 days, removed when you sign out).",
            "unisup_lang: your language.",
            "unisup_theme: light or dark mode.",
            "unisup_motion: whether animations are on.",
            "unisup_explore_mode: Simple or Detailed search.",
            "unisup_onb_mode: how you like to answer the onboarding questions.",
          ],
          "They never leave your device except the sign-in token, which is sent to UniSup only. To remove them, sign out and clear this site's data in your browser settings.",
          "Other services the page loads (map tiles, font, map library) are listed in the [privacy policy](/privacy).",
        ],
      },
      fr: {
        title: "Cookies et stockage",
        body: [
          "UniSup ne dépose aucun cookie et n'utilise aucun traceur : il n'y a donc pas de bandeau de consentement. Pour se souvenir de quelques réglages, le site garde de petites valeurs dans le stockage local de votre navigateur :",
          [
            "unisup_token : garde votre session ouverte (expire au bout de 7 jours, supprimé à la déconnexion).",
            "unisup_lang : votre langue.",
            "unisup_theme : mode clair ou sombre.",
            "unisup_motion : animations activées ou non.",
            "unisup_explore_mode : recherche simple ou détaillée.",
            "unisup_onb_mode : votre façon de répondre aux questions d'onboarding.",
          ],
          "Ces valeurs restent sur votre appareil, sauf le jeton de connexion, envoyé uniquement à UniSup. Pour les supprimer, déconnectez-vous puis effacez les données de ce site dans les réglages du navigateur.",
          "Les autres services chargés par la page (carte, police, bibliothèque de carte) sont listés dans la [politique de confidentialité](/privacy).",
        ],
      },
    },

    "/accessibility": {
      en: {
        title: "Accessibility",
        body: [
          "We aim to meet WCAG 2.2 level AA. The site has not had an external audit yet, so it is partially conformant.",
          { h: "What works" },
          [
            "A skip link at the top of every page jumps straight to the content.",
            "Light and dark themes, and animations you can turn off from the menu.",
            "The search results are plain tables and lists, readable by screen readers.",
            "The interface can be switched to any of the 24 EU languages.",
          ],
          { h: "Known problems" },
          [
            "The maps are hard to use with a screen reader. Every school on a map is also in the list next to it.",
            "Some pages are only partly translated outside English and French.",
          ],
          { h: "Tell us" },
          "If something blocks you, write to {email} with the page and what happened. We will reply and, where we can, give you the information another way.",
        ],
      },
      fr: {
        title: "Accessibilité",
        body: [
          "Nous visons le niveau AA des WCAG 2.2. Le site n'a pas encore été audité par un tiers : il est donc partiellement conforme.",
          { h: "Ce qui fonctionne" },
          [
            "Un lien d'évitement en haut de chaque page mène directement au contenu.",
            "Thèmes clair et sombre, et animations désactivables depuis le menu.",
            "Les résultats de recherche sont de simples tableaux et listes, lisibles par les lecteurs d'écran.",
            "L'interface peut passer dans chacune des 24 langues de l'UE.",
          ],
          { h: "Problèmes connus" },
          [
            "Les cartes sont difficiles à utiliser avec un lecteur d'écran. Chaque école d'une carte figure aussi dans la liste à côté.",
            "Certaines pages ne sont que partiellement traduites hors anglais et français.",
          ],
          { h: "Nous écrire" },
          "Si quelque chose vous bloque, écrivez à {email} en indiquant la page et ce qui s'est passé. Nous répondrons et, si possible, vous donnerons l'information autrement.",
        ],
      },
    },
  };

  const isFr = () => api.getLang() === "fr";

  function matchMarkdownLink(text, start) {
    const closeBracket = text.indexOf("]", start + 1);
    if (closeBracket <= start + 1 || text[closeBracket + 1] !== "(") return null;
    const closeParen = text.indexOf(")", closeBracket + 2);
    if (closeParen <= closeBracket + 2) return null;
    return {
      end: closeParen + 1,
      label: text.slice(start + 1, closeBracket),
      url: text.slice(closeBracket + 2, closeParen),
    };
  }

  function buildRichLink(label, url) {
    if (url.startsWith("/")) {
      return el("a", {
        href: url,
        text: label,
        onClick: (e) => { e.preventDefault(); navigate(url); },
      });
    }
    return el("a", { href: url, target: "_blank", rel: "noopener noreferrer", text: label });
  }

  // Turn the inline markers of one block of text into text, links and the contact address.
  function richText(text) {
    const out = [];
    let pos = 0;
    let plainStart = 0;
    while (pos < text.length) {
      if (text.startsWith("{email}", pos)) {
        if (pos > plainStart) out.push(text.slice(plainStart, pos));
        out.push(el("a", { href: `mailto:${CONTACT}`, text: CONTACT }));
        pos += 7;
        plainStart = pos;
        continue;
      }
      const link = text[pos] === "[" ? matchMarkdownLink(text, pos) : null;
      if (link) {
        if (pos > plainStart) out.push(text.slice(plainStart, pos));
        out.push(buildRichLink(link.label, link.url));
        pos = link.end;
        plainStart = pos;
        continue;
      }
      pos += 1;
    }
    if (plainStart < text.length) out.push(text.slice(plainStart));
    return out;
  }

  function renderPage(path, root) {
    const fr = isFr();
    const page = PAGES[path][fr ? "fr" : "en"];
    document.title = `UniSup · ${page.title}`;
    const body = page.body.map((block) => {
      if (Array.isArray(block)) return el("ul", {}, block.map((item) => el("li", {}, richText(item))));
      if (block && block.h) return el("h2", { text: block.h });
      return el("p", {}, richText(block));
    });
    root.appendChild(el("article", { class: "page-section container legal-page" }, [
      el("h1", { text: page.title }),
      ...body,
      el("p", { class: "legal-updated", text: fr ? `Mis à jour le ${UPDATED.fr}` : `Last updated ${UPDATED.en}` }),
    ]));
    globalThis.scrollTo(0, 0);
  }

  const routes = {};
  Object.keys(PAGES).forEach((path) => { routes[path] = (root) => renderPage(path, root); });
  globalThis.UniSupRoutes = Object.assign(globalThis.UniSupRoutes || {}, routes);

  const year = document.getElementById("footer-year");
  if (year) year.textContent = String(new Date().getFullYear());
})();
