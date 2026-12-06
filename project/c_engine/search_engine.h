/*
** EPITECH PROJECT, 2026
** unisup
** File description:
** Header for the dynamic-criteria university search and scoring C engine.
**
** Layout contract: fields added after the first release are appended at the
** END of each struct and are designed so that a zero value keeps the original
** behaviour. Positional initialisers (see test_search.c) and the ctypes
** mirrors in server/search_bridge.py must follow this exact order.
*/

#ifndef UNISUP_SEARCH_ENGINE_H_
    #define UNISUP_SEARCH_ENGINE_H_

    #define CRIT_TYPE_NUM 0
    #define CRIT_TYPE_BOOL 1
    #define CRIT_TYPE_ENUM 2

/* Result admission_prob value meaning "no admission data, do not guess". */
    #define ADMISSION_UNKNOWN (-1.0)

typedef struct criterion_val_s {
    int criterion_id;
    int value_type;
    double num_val;
    int bool_val;
} criterion_val_t;

typedef struct university_item_s {
    int id;
    int category_id;
    int is_public;
    char country_code[4];
    double acceptance_rate;
    double min_grade;
    double tuition_eur;
    int num_criteria;
    const criterion_val_t *criteria;
    int sector_unknown;
    int admission_unknown;
    int tuition_estimated;
    double prior_offset;
} university_item_t;

typedef struct query_pref_s {
    int criterion_id;
    int value_type;
    double target_num;
    int bool_val;
    double weight;
    int higher_is_better;
    int enforce_bounds;
    double min_bound;
    double max_bound;
    double scale_span;
} query_pref_t;

typedef struct search_query_s {
    int category_id;
    int public_filter;
    char country_code[4];
    double student_grade;
    double max_budget;
    int max_results;
    int num_prefs;
    const query_pref_t *prefs;
    double prior_weight;
    double realism_weight;
} search_query_t;

typedef struct search_result_s {
    int university_id;
    double match_score;
    double admission_prob;
    double rank_score;
    double coverage;
    int known_prefs;
    int unknown_prefs;
} search_result_t;

int search_universities(const university_item_t *unis, int num_unis,
    const search_query_t *query, search_result_t *out_results);

#endif
