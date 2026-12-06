"""Unit and integration tests for the Parcoursup government API and local DB sync."""

import json
import os
from pathlib import Path
import secrets
import sys
import tempfile
import threading
import unittest
from unittest.mock import MagicMock, patch
from urllib.request import Request, urlopen

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from project.server import db, gov_api_service, seed_data, university_service
from project.server.main import create_server


SAMPLE_RECORDS = [
    {
        "session": "2025",
        "contrat_etab": "Public",
        "cod_uai": "0755890V",
        "cod_aff_form": "28675",
        "g_ea_lib_vx": "Sorbonne université",
        "dep": "75",
        "dep_lib": "Paris",
        "region_etab_aff": "Ile-de-France",
        "acad_mies": "Paris",
        "ville_etab": "Paris",
        "lib_for_voe_ins": "Licence - Parcours d'Accès Spécifique Santé (PASS)",
        "select_form": "formation sélective",
        "fili": "PASS",
        "lib_comp_voe_ins": "Sorbonne université - PASS",
        "form_lib_voe_acc": "PASS",
        "detail_forma": "Santé",
        "g_olocalisation_des_formations": {"lat": 48.8501, "lon": 2.3452},
        "capa_fin": 1200,
        "voe_tot": 9500,
        "nb_voe_pp": 9200,
        "prop_tot": 2100,
        "acc_tot": 1150,
        "ran_grp1": 1800,
        "taux_acces_ens": 16.0,
        "pct_f": 68.0,
        "pct_bours": 19.0,
        "pct_neobac": 94.0,
        "pct_sansmention": 5.0,
        "pct_ab": 20.0,
        "pct_b": 35.0,
        "pct_tb": 35.0,
        "pct_tbf": 5.0,
        "part_acces_gen": 96.0,
        "part_acces_tec": 3.0,
        "part_acces_pro": 1.0,
        "lien_form_psup": "https://dossier.parcoursup.fr/Candidats/public/fiches/afficherFicheFormation?g_ta_cod=28675",
        "etablissement_id_paysage": "e01",
    },
    {
        "session": "2025",
        "contrat_etab": "Privé enseignement supérieur",
        "cod_uai": "0512115X",
        "cod_aff_form": "2519",
        "g_ea_lib_vx": "CESI Campus de Reims",
        "dep": "51",
        "dep_lib": "Marne",
        "region_etab_aff": "Grand-Est",
        "acad_mies": "Reims",
        "ville_etab": "Reims",
        "lib_for_voe_ins": "Formation d'ingénieur Bac + 5 - Cycle Préparatoire Intégré en apprentissage",
        "select_form": "formation sélective",
        "fili": "Ecole d'Ingénieur",
        "lib_comp_voe_ins": "CESI - Cycle Préparatoire Intégré",
        "form_lib_voe_acc": "Formations des écoles d'ingénieurs",
        "detail_forma": "Cycle Préparatoire Intégré",
        "g_olocalisation_des_formations": {"lat": 49.2316, "lon": 4.01244},
        "capa_fin": 42,
        "voe_tot": 722,
        "nb_voe_pp": 707,
        "prop_tot": 105,
        "acc_tot": 26,
        "ran_grp1": 373,
        "taux_acces_ens": 38.0,
        "pct_f": 19.0,
        "pct_bours": 4.0,
        "pct_neobac": 92.0,
        "pct_sansmention": 33.0,
        "pct_ab": 54.0,
        "pct_b": 12.0,
        "pct_tb": 0.0,
        "pct_tbf": 0.0,
        "part_acces_gen": 80.0,
        "part_acces_tec": 20.0,
        "part_acces_pro": 0.0,
        "lien_form_psup": "https://dossier.parcoursup.fr/Candidats/public/fiches/afficherFicheFormation?g_ta_cod=2519",
        "etablissement_id_paysage": "e02",
    },
]

SAMPLE_CARTO = [
    {
        "annee": "2026",
        "etab_uai": "0512115X",
        "etab_nom": "CESI Campus de Reims",
        "tc": "Privé enseignement supérieur",
        "commune": "Reims",
        "departement": "Marne",
        "region": "Grand-Est",
        "etab_url": "https://www.cesi.fr",
        "fiche": "https://dossier.parcoursup.fr/Candidat/carte?g_ta_cod=2519",
        "int": ["Internat possible"],
        "app": ["Formations en apprentissage"],
        "amg": ["Aménagements handicap"],
        "etab_gps": {"lat": 49.2316, "lon": 4.01244},
        "gta": "2519",
    }
]

SAMPLE_APPRENTICE = [
    {
        "session": "2025",
        "cod_uai": "0340011C",
        "g_ea_lib_vx": "Lycée polyvalent Jean Moulin",
        "contrat_etab": "Public",
        "dep_lib": "Hérault",
        "region_etab_aff": "Occitanie",
        "ville_etab": "Béziers",
        "cod_aff_form": "25628",
        "fili": "5_BTS",
        "lib_for_voe_ins": "BTS - Electrotechnique - en apprentissage",
        "g_olocalisation_des_formations": "43.3432, 3.23372",
        "capa_fin": 15,
        "voe_tot": 20,
        "prop_tot": 8,
        "lien_form_psup": "https://dossier.parcoursup.fr/Candidats/public/fiches/afficherFicheFormation?g_ta_cod=25628",
    }
]

SAMPLE_SPECIALTY = [
    {
        "doublette": ["Mathématiques", "Physique-Chimie"],
        "regroupement_de_formations": "CPGE scientifiques",
        "formation": "MPSI",
        "libelle_complet": "1 - CPGE scientifiques - MPSI",
        "voeux": 45000,
        "propositions_d_admissions": 18000,
        "acceptations": 5200,
        "annee_du_bac": "2025",
    }
]


class GovApiServiceTest(unittest.TestCase):
    def test_fetch_parcoursup_records_headers_and_params(self) -> None:
        mock_response = MagicMock()
        mock_response.json.return_value = {"total_count": 1, "results": [{"g_ea_lib_vx": "Test"}]}
        mock_response.raise_for_status.return_value = None

        with patch.dict(os.environ, {"API_KEY": "secret-test-key"}):
            with patch("project.server.gov_api_service.requests.get", return_value=mock_response) as mock_get:
                data = gov_api_service.fetch_parcoursup_records(limit=10, offset=0, lang="fr")

        self.assertEqual(data["total_count"], 1)
        mock_get.assert_called_once()
        _, kwargs = mock_get.call_args
        self.assertEqual(
            kwargs["headers"],
            {
                "Content-Type": "application/json",
                "Authorization": "Apikey secret-test-key",
            },
        )
        self.assertEqual(
            kwargs["params"],
            {"lang": "fr", "limit": 10, "offset": 0},
        )

    def test_download_all_parcoursup_records_streams_jsonl(self) -> None:
        jsonl_lines = [json.dumps(r) for r in SAMPLE_RECORDS]
        mock_resp = MagicMock()
        mock_resp.__enter__.return_value = mock_resp
        mock_resp.__exit__.return_value = False
        mock_resp.iter_lines.return_value = iter(jsonl_lines)
        mock_resp.raise_for_status.return_value = None

        with patch("project.server.gov_api_service.requests.get", return_value=mock_resp) as mock_get:
            rows = gov_api_service.download_all_parcoursup_records(lang="fr")

        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["cod_aff_form"], "28675")
        self.assertEqual(rows[1]["cod_uai"], "0512115X")
        mock_get.assert_called_once()

    def test_sync_all_datasets_preserves_raw_json_and_enriches_db(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "psup_test.db")
            db.init_db(db_path)
            with db.get_connection(db_path) as conn:
                seed_data.seed_demo_universities(conn)
                conn.commit()

                summary = gov_api_service.sync_parcoursup_to_db(conn, records=SAMPLE_RECORDS)
                self.assertEqual(summary["formations_synced"], 2)
                self.assertEqual(summary["universities_synced"], 2)
                self.assertEqual(summary["session"], "2025")

                carto_n = gov_api_service.sync_cartography_to_db(conn, records=SAMPLE_CARTO)
                app_n = gov_api_service.sync_apprenticeships_to_db(conn, records=SAMPLE_APPRENTICE)
                spec_n = gov_api_service.sync_specialties_to_db(conn, records=SAMPLE_SPECIALTY)
                self.assertEqual(carto_n, 1)
                self.assertEqual(app_n, 1)
                self.assertEqual(spec_n, 1)

                # Re-running sync is idempotent
                summary_2 = gov_api_service.sync_parcoursup_to_db(conn, records=SAMPLE_RECORDS)
                self.assertEqual(summary_2["formations_synced"], 2)

                status = gov_api_service.get_parcoursup_sync_status(conn)
                self.assertTrue(status["synced"])
                self.assertEqual(status["formations_count"], 2)
                self.assertEqual(status["cartography_count"], 1)
                self.assertEqual(status["apprenticeships_count"], 1)
                self.assertEqual(status["specialties_count"], 1)

                # Historical 2018 record without cod_aff_form or ville_etab
                hist_2018 = [
                    {
                        "session": "2018",
                        "cod_uai": "0755890V",
                        "g_ea_lib_vx": "Sorbonne université",
                        "dep": "75",
                        "dep_lib": "Paris",
                        "fili": "Licence",
                        "form_lib_voe_acc": "Licence",
                        "fil_lib_voe_acc": "Informatique",
                        "lien_form_psup": "https://dossier.parcoursup.fr/Candidats/public/fiches/afficherFicheFormation?g_ta_cod=9991",
                    }
                ]
                hist_sum = gov_api_service.sync_parcoursup_to_db(
                    conn, records=hist_2018, dataset_id="fr-esr-parcoursup-2018", update_universities=False
                )
                self.assertEqual(hist_sum["formations_synced"], 1)
                self.assertEqual(
                    gov_api_service.query_local_parcoursup(conn, session="2018")["total_count"], 1
                )
                self.assertEqual(
                    gov_api_service.query_local_parcoursup(conn, session="all", q="Sorbonne")["total_count"], 2
                )

                broad_uni_records = [
                    {"g_ea_lib_vx": "Université de Lille", "fili": "Licence", "lib_for_voe_ins": "Cinéma et audiovisuel", "fil_lib_voe_acc": "Arts"},
                    {"g_ea_lib_vx": "Université de Lille", "fili": "Licence", "lib_for_voe_ins": "Informatique", "fil_lib_voe_acc": "Informatique"},
                    {"g_ea_lib_vx": "Université de Lille", "fili": "Licence", "lib_for_voe_ins": "Mathématiques", "fil_lib_voe_acc": "Mathématiques"},
                    {"g_ea_lib_vx": "Université de Lille", "fili": "Licence", "lib_for_voe_ins": "Droit", "fil_lib_voe_acc": "Droit"},
                    {"g_ea_lib_vx": "Université de Lille", "fili": "Licence", "lib_for_voe_ins": "Physique", "fil_lib_voe_acc": "Physique"},
                ]
                self.assertEqual(
                    gov_api_service._pick_category_code(broad_uni_records, True),
                    "public_university",
                )

                # Sorbonne matches seeded entry and keeps full raw fields
                sorbonne_rows = conn.execute(
                    "SELECT id, slug, acceptance_rate FROM universities WHERE slug = 'sorbonne-universite'"
                ).fetchall()
                self.assertEqual(len(sorbonne_rows), 1)
                self.assertEqual(sorbonne_rows[0]["acceptance_rate"], 16.0)

                detail = university_service.get_university_detail(conn, sorbonne_rows[0]["id"], "fr")
                self.assertIsNotNone(detail)
                self.assertEqual(len(detail["parcoursup_formations"]), 1)
                self.assertEqual(detail["parcoursup_formations"][0]["nb_voe_pp"], 9200)
                self.assertEqual(detail["parcoursup_formations"][0]["ran_grp1"], 1800)

                # Cartography enriched CESI website and criteria
                cesi = conn.execute("SELECT website FROM universities WHERE slug = 'psup-0512115x'").fetchone()
                self.assertEqual(cesi["website"], "https://www.cesi.fr")

                local_reims = gov_api_service.query_local_parcoursup(conn, q="Reims")
                self.assertEqual(local_reims["total_count"], 1)
                self.assertEqual(local_reims["source"], "local_db")
                rec = local_reims["results"][0]
                self.assertEqual(rec["g_ea_lib_vx"], "CESI Campus de Reims")
                self.assertEqual(rec["ran_grp1"], 373)

    def test_http_sync_and_local_parcoursup_endpoints(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "http_psup.db")
            server = create_server(host="127.0.0.1", port=0, db_path=db_path)
            host, port = server.server_address
            base_url = f"http://{host}:{port}"
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                with urlopen(f"{base_url}/api/gov/parcoursup/status") as resp:
                    status_before = json.loads(resp.read().decode("utf-8"))
                self.assertFalse(status_before["synced"])

                with patch("project.server.gov_api_service.requests.get", side_effect=AssertionError("Must not call live API")):
                    with urlopen(f"{base_url}/api/gov/parcoursup?limit=10") as resp:
                        empty_local = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(empty_local["source"], "local_db")
                self.assertEqual(empty_local["total_count"], 0)
                self.assertEqual(empty_local["results"], [])

                def fake_download(*, dataset_id=gov_api_service.PARCOURSUP_DATASET, **_kwargs):
                    if dataset_id == gov_api_service.PARCOURSUP_CARTO_DATASET:
                        return SAMPLE_CARTO
                    if dataset_id == gov_api_service.PARCOURSUP_APPRENTICE_DATASET:
                        return SAMPLE_APPRENTICE
                    if dataset_id == gov_api_service.PARCOURSUP_SPECIALTY_DATASET:
                        return SAMPLE_SPECIALTY
                    return SAMPLE_RECORDS

                fake_catalog = [
                    {"dataset_id": gov_api_service.PARCOURSUP_DATASET, "title": "Parcoursup 2025", "records_count": 2},
                    {"dataset_id": gov_api_service.PARCOURSUP_CARTO_DATASET, "title": "Cartographie", "records_count": 1},
                    {"dataset_id": gov_api_service.PARCOURSUP_APPRENTICE_DATASET, "title": "Apprentissage", "records_count": 1},
                    {"dataset_id": gov_api_service.PARCOURSUP_SPECIALTY_DATASET, "title": "Specialites", "records_count": 1},
                ]
                from project.server import auth, db as server_db

                with server_db.get_connection(db_path) as conn:
                    _, reg_body = auth.register_user(
                        conn,
                        {"email": "admin_gov@example.com", "password": secrets.token_urlsafe(12), "full_name": "Gov Coordinator"},
                        "en",
                    )
                    conn.execute("UPDATE users SET role = 'admin' WHERE id = ?", (reg_body["user"]["id"],))
                    conn.commit()
                    admin_token = reg_body["token"]

                with patch("project.server.gov_api_service.fetch_parcoursup_catalog", return_value=fake_catalog):
                    with patch("project.server.gov_api_service.download_all_parcoursup_records", side_effect=fake_download):
                        req = Request(
                            f"{base_url}/api/gov/parcoursup/sync",
                            data=b"{}",
                            headers={"Content-Type": "application/json", "Authorization": f"Bearer {admin_token}"},
                            method="POST",
                        )
                        with urlopen(req) as resp:
                            sync_res = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(sync_res["status"], "synced")
                self.assertEqual(sync_res["datasets_synced"], 4)
                self.assertEqual(sync_res["formations_synced"], 2)
                self.assertEqual(sync_res["cartography_synced"], 1)
                self.assertEqual(sync_res["apprenticeships_synced"], 1)
                self.assertEqual(sync_res["specialties_synced"], 1)

                with urlopen(f"{base_url}/api/gov/parcoursup?q=PASS&limit=10") as resp:
                    local_res = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(local_res["source"], "local_db")
                self.assertEqual(local_res["total_count"], 1)
                self.assertEqual(local_res["results"][0]["nb_voe_pp"], 9200)

                with urlopen(f"{base_url}/api/gov/parcoursup/cartography?q=Reims") as resp:
                    carto_res = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(carto_res["total_count"], 1)

                with urlopen(f"{base_url}/api/gov/parcoursup/apprenticeships?q=Moulin") as resp:
                    app_res = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(app_res["total_count"], 1)

                with urlopen(f"{base_url}/api/gov/parcoursup/specialties?q=MPSI") as resp:
                    spec_res = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(spec_res["total_count"], 1)
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=5)

    def test_fetch_european_institutions(self) -> None:
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "meta": {"count": 1},
            "results": [
                {
                    "id": "https://openalex.org/I40120149",
                    "display_name": "University of Oxford",
                    "country_code": "GB",
                    "homepage_url": "https://www.ox.ac.uk",
                    "works_count": 500000,
                    "cited_by_count": 20000000,
                    "geo": {"city": "Oxford", "latitude": 51.75222, "longitude": -1.25596},
                }
            ],
        }
        mock_response.raise_for_status.return_value = None

        with patch("project.server.gov_api_service.requests.get", return_value=mock_response) as mock_get:
            res = gov_api_service.fetch_european_institutions(limit=10, q="Oxford", country_code="GB")

        self.assertEqual(res["total_count"], 1)
        self.assertEqual(res["source"], "openalex_europe")
        self.assertEqual(res["results"][0]["name"], "University of Oxford")
        self.assertEqual(res["results"][0]["city"], "Oxford")
        mock_get.assert_called_once()
        _, kwargs = mock_get.call_args
        self.assertIn("continent:europe,type:education,country_code:GB", kwargs["params"]["filter"])
        self.assertEqual(kwargs["params"]["search"], "Oxford")


if __name__ == "__main__":
    unittest.main()
