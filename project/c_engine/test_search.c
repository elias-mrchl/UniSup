/*
** EPITECH PROJECT, 2026
** unisup
** File description:
** Unit tests for the dynamic C university search engine.
*/

#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "search_engine.h"

static void test_dynamic_ranking(void)
{
    criterion_val_t c1[] = {{10, 0, 1200.0, 0}, {99, 1, 0.0, 1}};
    criterion_val_t c2[] = {{10, 0, 9000.0, 0}, {99, 1, 0.0, 0}};
    university_item_t unis[] = {
        {1, 1, 1, "FR", 25.0, 15.0, 170.0, 2, c1, 0, 0, 0, 0.0},
        {2, 2, 0, "DE", 60.0, 12.0, 9000.0, 2, c2, 0, 0, 0, 0.0}
    };
    query_pref_t prefs[] = {
        {10, 0, 2000.0, 0, 2.0, -1, 0, 0.0, 0.0, 10000.0},
        {99, 1, 0.0, 1, 1.0, 0, 0, 0.0, 0.0, 1.0}
    };
    search_query_t q = {-1, -1, "", 16.0, 12000.0, 10, 2, prefs, 0.0, 0.0};
    search_result_t res[2];
    int n = search_universities(unis, 2, &q, res);

    assert(n == 2 && res[0].university_id == 1);
    assert(res[0].match_score > 99.0 && res[0].admission_prob > 25.0);
    assert(res[0].coverage == 1.0 && res[0].known_prefs == 2);
    assert(res[1].university_id == 2);
}

static void test_filters_and_bounds(void)
{
    criterion_val_t c1[] = {{10, CRIT_TYPE_NUM, 500.0, 0}};
    criterion_val_t c2[] = {{10, CRIT_TYPE_NUM, 5000.0, 0}};
    university_item_t unis[] = {
        {1, 1, 1, "FR", 30.0, 14.0, 200.0, 1, c1, 0, 0, 0, 0.0},
        {2, 1, 1, "FR", 40.0, 14.0, 200.0, 1, c2, 0, 0, 0, 0.0}
    };
    query_pref_t prefs[] = {
        {10, CRIT_TYPE_NUM, 1000.0, 0, 1.0, -1, 1, 0.0, 2000.0, 5000.0}
    };
    search_query_t q = {1, 1, "FR", 14.0, 1000.0, 10, 1, prefs, 0.0, 0.0};
    search_result_t res[2];
    int n = search_universities(unis, 2, &q, res);

    assert(n == 1);
    assert(res[0].university_id == 1);
    assert(res[0].admission_prob > 29.0 && res[0].admission_prob < 31.0);
}

static void test_unknown_value_is_neutral_not_failing(void)
{
    criterion_val_t known[] = {{10, CRIT_TYPE_NUM, 500.0, 0}};
    university_item_t unis[] = {
        {1, 1, 1, "FR", 30.0, 14.0, 200.0, 1, known, 0, 0, 0, 0.0},
        {2, 1, 1, "DE", 30.0, 14.0, 200.0, 0, NULL, 0, 0, 0, 0.0}
    };
    query_pref_t prefs[] = {
        {10, CRIT_TYPE_NUM, 1000.0, 0, 1.0, -1, 1, 0.0, 2000.0, 5000.0}
    };
    search_query_t q = {-1, -1, "", -1.0, -1.0, 10, 1, prefs, 0.0, 0.0};
    search_result_t res[2];
    int n = search_universities(unis, 2, &q, res);

    assert(n == 2);
    assert(res[0].university_id == 1 && res[0].match_score > 99.0);
    assert(res[1].university_id == 2);
    assert(fabs(res[1].match_score - 50.0) < 1e-9);
    assert(res[1].coverage == 0.0 && res[1].unknown_prefs == 1);
}

static void test_partial_coverage_is_shrunk_to_neutral(void)
{
    criterion_val_t half[] = {{10, CRIT_TYPE_NUM, 100.0, 0}};
    criterion_val_t full[] = {{10, CRIT_TYPE_NUM, 100.0, 0},
        {11, CRIT_TYPE_NUM, 100.0, 0}};
    university_item_t unis[] = {
        {1, 1, 1, "FR", 30.0, 14.0, 0.0, 1, half, 0, 0, 0, 0.0},
        {2, 1, 1, "FR", 30.0, 14.0, 0.0, 2, full, 0, 0, 0, 0.0}
    };
    query_pref_t prefs[] = {
        {10, CRIT_TYPE_NUM, 100.0, 0, 1.0, 0, 0, 0.0, 0.0, 100.0},
        {11, CRIT_TYPE_NUM, 100.0, 0, 1.0, 0, 0, 0.0, 0.0, 100.0}
    };
    search_query_t q = {-1, -1, "", -1.0, -1.0, 10, 2, prefs, 0.0, 0.0};
    search_result_t res[2];
    int n = search_universities(unis, 2, &q, res);

    assert(n == 2 && res[0].university_id == 2);
    assert(fabs(res[0].match_score - 100.0) < 1e-9);
    assert(fabs(res[1].match_score - 75.0) < 1e-9);
    assert(fabs(res[1].coverage - 0.5) < 1e-9);
}

static void test_admission_unknown_is_not_invented(void)
{
    university_item_t unis[] = {
        {1, 1, 1, "FR", 0.0, 0.0, 0.0, 0, NULL, 0, 1, 0, 0.0},
        {2, 1, 1, "FR", 40.0, 12.0, 0.0, 0, NULL, 0, 0, 0, 0.0}
    };
    search_query_t q = {-1, -1, "", 12.0, -1.0, 10, 0, NULL, 0.0, 0.0};
    search_result_t res[2];
    int n = search_universities(unis, 2, &q, res);

    assert(n == 2);
    for (int i = 0; i < n; i++) {
        if (res[i].university_id == 1)
            assert(res[i].admission_prob == ADMISSION_UNKNOWN);
        else
            assert(res[i].admission_prob > 35.0 && res[i].admission_prob < 45.0);
    }
}

static void test_no_grade_returns_base_rate(void)
{
    university_item_t unis[] = {
        {1, 1, 1, "FR", 33.0, 12.0, 0.0, 0, NULL, 0, 0, 0, 0.0}
    };
    search_query_t q = {-1, -1, "", -1.0, -1.0, 10, 0, NULL, 0.0, 0.0};
    search_result_t res[1];

    assert(search_universities(unis, 1, &q, res) == 1);
    assert(fabs(res[0].admission_prob - 33.0) < 1e-9);
}

static void test_budget_estimate_slack_and_sector_unknown(void)
{
    university_item_t unis[] = {
        {1, 1, 1, "NL", 30.0, 12.0, 2700.0, 0, NULL, 0, 0, 1, 0.0},
        {2, 1, 1, "NL", 30.0, 12.0, 2700.0, 0, NULL, 0, 0, 0, 0.0},
        {3, 1, 1, "NL", 30.0, 12.0, 100.0, 0, NULL, 1, 0, 0, 0.0},
        {4, 1, 0, "NL", 30.0, 12.0, 100.0, 0, NULL, 0, 0, 0, 0.0}
    };
    search_query_t q = {-1, 1, "", -1.0, 2500.0, 10, 0, NULL, 0.0, 0.0};
    search_result_t res[4];
    int n = search_universities(unis, 4, &q, res);
    int seen1 = 0;
    int seen2 = 0;
    int seen3 = 0;

    for (int i = 0; i < n; i++) {
        seen1 |= res[i].university_id == 1;
        seen2 |= res[i].university_id == 2;
        seen3 |= res[i].university_id == 3;
        assert(res[i].university_id != 4);
    }
    assert(seen1 && !seen2 && seen3 && n == 2);
}

static void test_prior_breaks_ties_and_realism_demotes_long_shots(void)
{
    university_item_t unis[] = {
        {1, 1, 1, "FR", 60.0, 12.0, 0.0, 0, NULL, 0, 0, 0, 0.0},
        {2, 1, 1, "FR", 60.0, 12.0, 0.0, 0, NULL, 0, 0, 0, 40.0},
        {3, 1, 1, "FR", 2.0, 18.0, 0.0, 0, NULL, 0, 0, 0, 50.0}
    };
    search_query_t q = {-1, -1, "", 12.0, -1.0, 10, 0, NULL, 4.0, 0.35};
    search_result_t res[3];
    int n = search_universities(unis, 3, &q, res);

    assert(n == 3);
    assert(res[0].university_id == 2);
    assert(res[1].university_id == 1);
    assert(res[2].university_id == 3);
    assert(res[2].match_score == 50.0);
}

static void test_bad_input_is_safe(void)
{
    search_query_t q = {-1, -1, "", -1.0, -1.0, 10, 3, NULL, 0.0, 0.0};
    university_item_t unis[] = {
        {1, 1, 1, "FR", 30.0, 14.0, 0.0, 0, NULL, 0, 0, 0, 0.0}
    };
    search_result_t res[1];

    assert(search_universities(NULL, 1, &q, res) == 0);
    assert(search_universities(unis, 0, &q, res) == 0);
    assert(search_universities(unis, 1, &q, res) == 1);
    assert(fabs(res[0].match_score - 50.0) < 1e-9);
}

int main(void)
{
    test_dynamic_ranking();
    test_filters_and_bounds();
    test_unknown_value_is_neutral_not_failing();
    test_partial_coverage_is_shrunk_to_neutral();
    test_admission_unknown_is_not_invented();
    test_no_grade_returns_base_rate();
    test_budget_estimate_slack_and_sector_unknown();
    test_prior_breaks_ties_and_realism_demotes_long_shots();
    test_bad_input_is_safe();
    printf("All C search engine tests passed.\n");
    return 0;
}
