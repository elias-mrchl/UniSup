/*
** EPITECH PROJECT, 2026
** unisup
** File description:
** Dynamic criteria university filtering, scoring, and admission probability.
**
** Design rules
**  - A missing value is UNKNOWN, never "bad": it passes numeric bounds and is
**    scored neutrally. Coverage shrinkage pulls a record with little data
**    towards 50 so a sparsely documented university can neither win nor lose
**    only because nobody filled in its row.
**  - An admission probability is only reported when there is data behind it
**    (ADMISSION_UNKNOWN otherwise) - the old engine invented 50 %.
**  - Ranking = preference fit, a small prestige/size prior (tie-breaker) and a
**    realism factor that demotes, but never hides, long-shot schools.
*/

#include <math.h>
#include <stdlib.h>
#include <string.h>
#include "search_engine.h"

static const double GRADE_LOGIT_SLOPE = 0.55;
static const double NEUTRAL_SCORE = 50.0;
/* Tuition marked as an estimate is only rejected beyond this multiple of the
** budget: it is an indicative figure, not a published fee. */
static const double ESTIMATE_BUDGET_SLACK = 1.25;
/* Admission probability (%) from which a school is not demoted for realism. */
static const double REALISM_TARGET_PROB = 30.0;

typedef struct score_acc_s {
    double known_sum;
    double known_weight;
    double unknown_weight;
    int known;
    int unknown;
} score_acc_t;

static int matches_budget(const university_item_t *uni, double max_budget)
{
    double limit = max_budget;

    if (max_budget < 0.0)
        return 1;
    if (uni->tuition_estimated)
        limit = max_budget * ESTIMATE_BUDGET_SLACK;
    return uni->tuition_eur <= limit;
}

static int matches_filters(const university_item_t *uni,
    const search_query_t *q)
{
    if (q->category_id >= 0 && uni->category_id != q->category_id)
        return 0;
    if (q->public_filter >= 0 && !uni->sector_unknown &&
        uni->is_public != q->public_filter)
        return 0;
    if (q->country_code[0] != '\0' &&
        strncmp(uni->country_code, q->country_code, 3) != 0)
        return 0;
    return matches_budget(uni, q->max_budget);
}

static const criterion_val_t *find_criterion(const university_item_t *uni,
    int crit_id)
{
    if (!uni || !uni->criteria || uni->num_criteria <= 0)
        return NULL;
    for (int i = 0; i < uni->num_criteria; i++) {
        if (uni->criteria[i].criterion_id == crit_id)
            return &uni->criteria[i];
    }
    return NULL;
}

static int passes_pref_bounds(const criterion_val_t *val,
    const query_pref_t *pref)
{
    if (!pref->enforce_bounds || pref->value_type != CRIT_TYPE_NUM)
        return 1;
    if (val == NULL)
        return 1;
    if (!isfinite(val->num_val))
        return 0;
    if (isfinite(pref->min_bound) && val->num_val < pref->min_bound)
        return 0;
    if (isfinite(pref->max_bound) && val->num_val > pref->max_bound)
        return 0;
    return 1;
}

static double score_numeric(const criterion_val_t *val,
    const query_pref_t *pref)
{
    double span = (isfinite(pref->scale_span) && pref->scale_span > 0.0) ? pref->scale_span : 100.0;
    double diff = 0.0;

    if (!isfinite(val->num_val) || !isfinite(pref->target_num))
        return 0.5;
    if (pref->higher_is_better > 0) {
        if (val->num_val >= pref->target_num)
            return 1.0;
        diff = (pref->target_num - val->num_val) / span;
        return fmax(0.0, fmin(1.0, 1.0 - diff));
    }
    if (pref->higher_is_better < 0) {
        if (val->num_val <= pref->target_num)
            return 1.0;
        diff = (val->num_val - pref->target_num) / span;
        return fmax(0.0, fmin(1.0, 1.0 - diff));
    }
    diff = fabs(val->num_val - pref->target_num) / span;
    return fmax(0.0, fmin(1.0, 1.0 - diff));
}

static double score_criterion(const criterion_val_t *val,
    const query_pref_t *pref)
{
    if (pref->value_type == CRIT_TYPE_BOOL)
        return (val->bool_val == pref->bool_val) ? 1.0 : 0.0;
    if (pref->value_type == CRIT_TYPE_ENUM)
        return (fabs(val->num_val - pref->target_num) < 0.001) ? 1.0 : 0.0;
    return score_numeric(val, pref);
}

static void accumulate_pref(score_acc_t *acc, const criterion_val_t *val,
    const query_pref_t *pref)
{
    if (!isfinite(pref->weight) || pref->weight <= 0.0)
        return;
    if (val == NULL) {
        acc->unknown_weight += pref->weight;
        acc->unknown++;
        return;
    }
    acc->known_sum += score_criterion(val, pref) * pref->weight;
    acc->known_weight += pref->weight;
    acc->known++;
}

static void finish_score(const score_acc_t *acc, search_result_t *res)
{
    double total = acc->known_weight + acc->unknown_weight;
    double known_avg = NEUTRAL_SCORE;

    res->known_prefs = acc->known;
    res->unknown_prefs = acc->unknown;
    if (total <= 0.0) {
        res->match_score = NEUTRAL_SCORE;
        res->coverage = 1.0;
        return;
    }
    if (acc->known_weight > 0.0)
        known_avg = acc->known_sum / acc->known_weight * 100.0;
    res->coverage = acc->known_weight / total;
    res->match_score = res->coverage * known_avg +
        (1.0 - res->coverage) * NEUTRAL_SCORE;
}

static int compute_match_score(const university_item_t *uni,
    const search_query_t *q, search_result_t *res)
{
    score_acc_t acc = {0.0, 0.0, 0.0, 0, 0};
    const criterion_val_t *val = NULL;

    if (q->num_prefs > 0 && !q->prefs) {
        res->match_score = NEUTRAL_SCORE;
        res->coverage = 1.0;
        return 1;
    }
    for (int i = 0; i < q->num_prefs; i++) {
        val = find_criterion(uni, q->prefs[i].criterion_id);
        if (!passes_pref_bounds(val, &q->prefs[i]))
            return 0;
        accumulate_pref(&acc, val, &q->prefs[i]);
    }
    finish_score(&acc, res);
    return 1;
}

static double compute_admission_prob(const university_item_t *uni,
    double grade)
{
    double rate = uni->acceptance_rate;
    double base = 0.5;
    double logit = 0.0;
    double prob = 0.0;

    if (uni->admission_unknown || !isfinite(rate) || rate <= 0.0)
        return ADMISSION_UNKNOWN;
    if (!isfinite(grade) || grade <= 0.0)
        return fmin(100.0, rate);
    if (!isfinite(uni->min_grade))
        return fmin(100.0, rate);
    base = rate / 100.0;
    base = base < 0.05 ? 0.05 : base;
    base = base > 0.95 ? 0.95 : base;
    logit = GRADE_LOGIT_SLOPE * (grade - uni->min_grade) +
        log(base / (1.0 - base));
    prob = 100.0 / (1.0 + exp(-logit));
    return fmax(1.0, fmin(99.0, prob));
}

static double compute_rank_score(const university_item_t *uni,
    const search_query_t *q, const search_result_t *res)
{
    double rank = res->match_score;
    double shortfall = 0.0;

    rank += q->prior_weight * (uni->prior_offset / 50.0);
    if (q->realism_weight > 0.0 && q->student_grade > 0.0 &&
        res->admission_prob >= 0.0) {
        shortfall = fmax(0.0, (REALISM_TARGET_PROB - res->admission_prob) /
            REALISM_TARGET_PROB);
        rank *= 1.0 - fmin(1.0, q->realism_weight) * shortfall;
    }
    return rank;
}

static int compare_results(const void *a, const void *b)
{
    const search_result_t *ra = (const search_result_t *) a;
    const search_result_t *rb = (const search_result_t *) b;
    int a_nan = isnan(ra->rank_score);
    int b_nan = isnan(rb->rank_score);

    if (a_nan != b_nan)
        return a_nan ? 1 : -1;
    if (!a_nan) {
        if (rb->rank_score > ra->rank_score)
            return 1;
        if (rb->rank_score < ra->rank_score)
            return -1;
        if (rb->match_score > ra->match_score)
            return 1;
        if (rb->match_score < ra->match_score)
            return -1;
    }
    return (ra->university_id > rb->university_id) -
        (ra->university_id < rb->university_id);
}

static void try_add_uni(const university_item_t *uni, const search_query_t *q,
    search_result_t *out, int *count)
{
    search_result_t *res = &out[*count];

    if (!matches_filters(uni, q))
        return;
    memset(res, 0, sizeof(*res));
    if (!compute_match_score(uni, q, res))
        return;
    res->university_id = uni->id;
    res->admission_prob = compute_admission_prob(uni, q->student_grade);
    res->rank_score = compute_rank_score(uni, q, res);
    (*count)++;
}

int search_universities(const university_item_t *unis, int num_unis,
    const search_query_t *query, search_result_t *out_results)
{
    int count = 0;

    if (!unis || !query || !out_results || num_unis <= 0)
        return 0;
    for (int i = 0; i < num_unis; i++)
        try_add_uni(&unis[i], query, out_results, &count);
    qsort(out_results, (size_t) count, sizeof(search_result_t),
        compare_results);
    if (query->max_results > 0 && count > query->max_results)
        return query->max_results;
    return count;
}
