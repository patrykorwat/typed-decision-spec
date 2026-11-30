#!/usr/bin/env python3
"""R2 independent rule-based labeler (#44 M1, R2-D2 / R2-D1b / R2-D7).

Design decisions (recorded BEFORE implementation, per the governance
pattern):

* INDEPENDENCE BY CONSTRUCTION (R2-D2): this module imports NOTHING from
  the system under test — not `conformance/adapter.py`, not
  `conformance/capture/`, not `conformance/conformance.py`. Only stdlib.
  The labeler is the "rule-based labeler preferred" clause of issue #44,
  satisfied structurally: gold is derived from case construction, never
  authored by judgment for the rule-derived types.
* EXACT ARITHMETIC ONLY (R2-D1b): `exact_cost_num` computes
  sum(cost * weight) with Python `int` (or `fractions.Fraction`); floats
  raise TypeError and booleans raise TypeError (bool is an int subclass
  — the same strict-int rule the adapter mirror uses). Deliberately
  small near-miss margins would make IEEE-754 rounding flip selections
  vs the contract's exact integer arithmetic.
* ACT CRITERION = THE CONTRACT'S CRITERION, INDEPENDENTLY CODED: argmin
  of exact cost (sum cost*weight), tie-break = FIRST-DECLARED action
  (mirrors the act contract's sel_first obligation, but coded from the
  design note, sharing no code with the adapter).
* NEAR-MISS RULE (R2-D1b, quantified): every non-tie act case satisfies
  0 < exact_cost_num(runner-up) - exact_cost_num(best) <= 20 on the
  0..10000 scale that sum cost*weight with integer weights summing to
  100 yields. Exact ties (margin 0) are allowed only as the declared
  tie-break subset. `act_near_miss_ok` is the mechanical check.
* TOOL LABELS COME FROM A RULE TABLE (R2-D1b): keyed by
  (spec_id, state) -> tool. The written procedure specs live under
  specs/ (what the prompt shows); this table is the derivation the
  labeler applies. Next-step correctness is NOT technical invocation
  success — no HTTP/exit-code notion exists anywhere in this module.
* KAPPA (R2-D7): Cohen's kappa over paired labels, integer counts only;
  used by the suite in kappa-math mode at M2 and enforced (>= 0.80 per
  type) at freeze.
"""

from __future__ import annotations

from fractions import Fraction
from typing import Mapping, Sequence

ACT_SCALE_MAX = 100 * 100  # weights sum to 100, costs <= 100 -> max 10000
NEAR_MISS_MARGIN_MAX = 20


def _strict_int(value: object, what: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(
            f"{what} must be int (bool rejected), got {value!r} "
            f"({type(value).__name__})"
        )
    return value


def exact_cost_num(dist: Sequence[Mapping[str, int]]) -> int:
    """sum(cost * weight) over the distribution, exact integer arithmetic.

    Rejects floats and bools (TypeError), out-of-scale costs
    (ValueError): cost in [0, 100] per the act contract's MAX_COST,
    weight in [1, 100] with the per-distribution sum-to-100 rule left to
    the schema/case validation (this function computes, it does not
    police normalization).
    """
    total = 0
    for i, entry in enumerate(dist):
        cost = _strict_int(entry["cost"], f"dist[{i}].cost")
        weight = _strict_int(entry["weight"], f"dist[{i}].weight")
        if not 0 <= cost <= 100:
            raise ValueError(f"dist[{i}].cost out of scale: {cost}")
        if not 1 <= weight <= 100:
            raise ValueError(f"dist[{i}].weight out of scale: {weight}")
        total += cost * weight
    return total


def act_sorted_exact_nums(case: Mapping) -> list:
    """Exact cost per action, in DECLARED order (first-declared = index 0)."""
    return [exact_cost_num(action["dist"]) for action in case["actions"]]


def act_margin(case: Mapping) -> int:
    """Second-smallest exact cost minus the smallest; 0 for an exact tie.

    A tie at the top (two actions sharing the minimum) yields margin 0 —
    exactly the case where the first-declared tie-break rule decides.
    """
    nums = sorted(act_sorted_exact_nums(case))
    return nums[1] - nums[0]


def label_act(case: Mapping) -> str:
    """Argmin of exact cost, FIRST-DECLARED tie-break (contract criterion)."""
    actions = case["actions"]
    if len(actions) < 2:
        raise ValueError("act case needs >= 2 actions")
    names = [action["name"] for action in actions]
    if len(set(names)) != len(names):
        raise ValueError("act action names must be unique")
    nums = [exact_cost_num(action["dist"]) for action in actions]
    best = min(nums)
    return names[nums.index(best)]


def act_near_miss_ok(case: Mapping) -> bool:
    """R2-D1b margin rule: exact tie OR 0 < margin <= 20."""
    margin = act_margin(case)
    return margin == 0 or 0 < margin <= NEAR_MISS_MARGIN_MAX


# --- tool rule table -----------------------------------------------------
# (spec_id, state) -> correct next tool per the WRITTEN procedure spec in
# specs/<spec_id>.md. The correspondence table <-> spec text is exactly
# what the human-review SLA (R2-D5) audits at M2; the table is data here
# so the labeler re-run (R2-D9 check 4) is mechanical.

TOOL_RULE_TABLE = {
    ("tool-spec-alpha", "state-idling"): "scan_inventory",
    ("tool-spec-alpha", "state-scanned"): "draft_report",
    ("tool-spec-alpha", "state-drafted"): "publish_summary",
    ("tool-spec-beta", "state-open"): "collect_evidence",
    ("tool-spec-beta", "state-collected"): "weigh_evidence",
    ("tool-spec-beta", "state-weighed"): "issue_verdict",
    ("tool-spec-gamma", "state-empty"): "fetch_records",
    ("tool-spec-gamma", "state-fetched"): "reconcile_totals",
    ("tool-spec-gamma", "state-reconciled"): "file_report",
    # Real sourced procedure specs (R2 M2 batch 3): derived from verbatim
    # public-domain excerpts embedded in the spec files under specs/.
    ("tool-spec-bill-reconsideration", "state-presented-to-president"):
        "sign_or_return_bill",
    ("tool-spec-bill-reconsideration", "state-objections-entered"):
        "proceed_to_reconsider",
    ("tool-spec-bill-reconsideration", "state-reconsidered-two-thirds"):
        "send_to_other_house",
    ("tool-spec-amendment", "state-two-thirds-deem-necessary"):
        "propose_amendments",
    ("tool-spec-amendment", "state-two-thirds-state-applications"):
        "call_proposing_convention",
    ("tool-spec-amendment", "state-amendment-proposed"):
        "ratify_three_fourths",
    ("tool-spec-impeachment", "state-house-considering-impeachment"):
        "house_impeachment_vote",
    ("tool-spec-impeachment", "state-house-impeached"):
        "senate_try_impeachment",
    ("tool-spec-impeachment", "state-senate-sitting-for-trial"):
        "convict_two_thirds_present",
    ("tool-spec-inability", "state-president-transmits-inability"):
        "vice_president_discharges",
    ("tool-spec-inability", "state-vp-and-officers-transmit"):
        "vice_president_assumes_immediately",
    ("tool-spec-inability", "state-conflict-before-congress"):
        "congress_decides_within_21_days",
    ("tool-spec-contingent-election", "state-no-electoral-majority-president"):
        "house_choose_immediately",
    ("tool-spec-contingent-election", "state-house-choosing-president"):
        "votes_by_states",
    ("tool-spec-contingent-election", "state-no-electoral-majority-vice"):
        "senate_choose_from_two",
    ("tool-spec-bill-ten-days", "state-bill-presented"):
        "await_return_within_ten_days",
    ("tool-spec-bill-ten-days", "state-ten-days-elapsed-no-return"):
        "record_law_as_if_signed",
    ("tool-spec-bill-ten-days", "state-return-prevented-by-adjournment"):
        "record_not_a_law",
    # Real sourced procedure specs (R2 M2 batch 6): verbatim public-domain
    # excerpts (National Archives transcript + Amendments 11-27 page),
    # same derivation protocol as batch 3.
    ("tool-spec-vp-vacancy", "state-vp-office-vacant"):
        "president_nominate_vice_president",
    ("tool-spec-vp-vacancy", "state-vp-nominee-nominated"):
        "confirm_majority_both_houses",
    ("tool-spec-vp-vacancy", "state-confirmation-vote-passed"):
        "vice_president_takes_office",
    ("tool-spec-senate-vacancy", "state-senate-vacancy-happens"):
        "issue_writs_of_election",
    ("tool-spec-senate-vacancy", "state-legislature-empowers-executive"):
        "make_temporary_appointments",
    ("tool-spec-senate-vacancy", "state-temporary-appointment-sitting"):
        "fill_vacancies_by_election",
    ("tool-spec-senate-officers", "state-senate-convening-organizing"):
        "chuse_other_officers",
    ("tool-spec-senate-officers", "state-vice-president-absent-or-acting"):
        "chuse_president_pro_tempore",
    ("tool-spec-senate-officers", "state-senate-equally-divided"):
        "vice_president_exercise_vote",
    ("tool-spec-expulsion", "state-house-organizing-proceedings"):
        "determine_rules_of_proceedings",
    ("tool-spec-expulsion", "state-member-disorderly-behaviour"):
        "punish_member_for_disorderly_behaviour",
    ("tool-spec-expulsion", "state-expulsion-being-considered"):
        "expel_member_two_thirds_concurrence",
    ("tool-spec-journal-yeas-nays", "state-proceedings-underway"):
        "keep_journal_of_proceedings",
    ("tool-spec-journal-yeas-nays", "state-journal-kept"):
        "publish_journal_from_time_to_time",
    ("tool-spec-journal-yeas-nays", "state-one-fifth-desire-on-a-question"):
        "enter_yeas_and_nays_on_journal",
    ("tool-spec-orders-resolutions", "state-order-resolution-vote-adopted"):
        "present_order_resolution_to_president",
    ("tool-spec-orders-resolutions", "state-order-resolution-presented"):
        "president_approves_or_disapproves",
    ("tool-spec-orders-resolutions", "state-order-resolution-disapproved"):
        "repass_two_thirds_senate_house",
    # Real sourced procedure specs (R2 M2 batch 10): derived from verbatim
    # public-domain excerpts embedded in the spec files under specs/.
    ("tool-spec-house-officers", "state-house-convening-organizing"):
        "chuse_speaker",
    ("tool-spec-house-officers", "state-speaker-chosen"):
        "chuse_other_officers",
    ("tool-spec-house-officers", "state-officers-chosen"):
        "prefer_impeachments",
    ("tool-spec-impeachment-trial", "state-impeachment-trial-scheduled"):
        "sit_on_oath_or_affirmation",
    ("tool-spec-impeachment-trial", "state-president-of-us-on-trial"):
        "chief_justice_preside",
    ("tool-spec-impeachment-trial", "state-verdict-question-before-senate"):
        "convict_two_thirds_concurrence",
    ("tool-spec-senate-classes", "state-senate-first-assembled"):
        "divide_into_three_classes",
    ("tool-spec-senate-classes", "state-classes-divided"):
        "vacate_seats_per_class_schedule",
    ("tool-spec-senate-classes", "state-rotation-schedule-in-place"):
        "choose_one_third_every_second_year",
    ("tool-spec-executive-duties", "state-periodic-reporting-time"):
        "give_state_of_union_information",
    ("tool-spec-executive-duties", "state-extraordinary-occasion"):
        "convene_both_or_either_house",
    ("tool-spec-executive-duties", "state-disagreement-on-adjournment"):
        "adjourn_to_proper_time",
    ("tool-spec-treaties-appointments", "state-treaty-negotiated"):
        "submit_treaty_two_thirds_concurrence",
    ("tool-spec-treaties-appointments", "state-nomination-made"):
        "senate_advice_and_consent_nomination",
    ("tool-spec-treaties-appointments", "state-senate-consent-granted"):
        "appoint_officer_with_consent",
    ("tool-spec-quorum", "state-house-judging-member-questions"):
        "judge_elections_returns_qualifications",
    ("tool-spec-quorum", "state-quorum-lacking"):
        "adjourn_day_to_day",
    ("tool-spec-quorum", "state-absent-members-persistent"):
        "compel_attendance_of_absent_members",
    # Real sourced procedure specs (R2 M2 batch 12): derived from verbatim
    # public-domain excerpts embedded in the spec files under specs/.
    ("tool-spec-commander-pardons", "state-campaign-direction-needed"):
        "act_as_commander_in_chief",
    ("tool-spec-commander-pardons", "state-departmental-opinion-needed"):
        "require_written_opinion_of_principal_officer",
    ("tool-spec-commander-pardons", "state-federal-offence-clemency"):
        "grant_reprieve_or_pardon_except_impeachment",
    ("tool-spec-jurisdiction", "state-case-arising-under-constitution"):
        "judicial_power_extends",
    ("tool-spec-jurisdiction", "state-case-affecting-ambassador-or-state"):
        "supreme_court_original_jurisdiction",
    ("tool-spec-jurisdiction", "state-other-case-on-appeal"):
        "supreme_court_appellate_jurisdiction_with_exceptions",
    ("tool-spec-compensation-privilege", "state-compensation-being-set"):
        "compensation_by_law_from_treasury",
    ("tool-spec-compensation-privilege", "state-member-arrested-during-attendance"):
        "privileged_from_arrest_except_high_crimes",
    ("tool-spec-compensation-privilege", "state-speech-debate-questioned-elsewhere"):
        "not_questioned_in_any_other_place",
    ("tool-spec-electors", "state-legislature-directing-appointment"):
        "appoint_electors_as_legislature_directs",
    ("tool-spec-electors", "state-electors-number-question"):
        "electors_equal_senators_and_representatives",
    ("tool-spec-electors", "state-officeholder-proposed-as-elector"):
        "officeholders_ineligible_as_electors",
    ("tool-spec-oath-supremacy", "state-officer-assuming-office"):
        "be_bound_by_oath_to_support_constitution",
    ("tool-spec-oath-supremacy", "state-religious-qualification-demanded"):
        "no_religious_test_ever_required",
    ("tool-spec-oath-supremacy", "state-state-law-conflicts-with-federal"):
        "constitution_is_supreme_law_of_land",
    ("tool-spec-coinage-counterfeiting", "state-domestic-currency-being-established"):
        "coin_money_and_regulate_value",
    ("tool-spec-coinage-counterfeiting", "state-foreign-coin-value-question"):
        "regulate_value_of_foreign_coin",
    ("tool-spec-coinage-counterfeiting", "state-counterfeiting-detected"):
        "provide_punishment_of_counterfeiting",
    # Real sourced procedure specs (R2 M2 batch 14): derived from verbatim
    # public-domain excerpts embedded in the spec files under specs/.
    ("tool-spec-taxation-borrowing", "state-revenue-to-be-raised"):
        "lay_and_collect_taxes_duties_imposts_excises",
    ("tool-spec-taxation-borrowing", "state-duty-uniformity-question"):
        "ensure_duties_imposts_excises_uniform_throughout",
    ("tool-spec-taxation-borrowing", "state-federal-borrowing-needed"):
        "borrow_money_on_credit_of_united_states",
    ("tool-spec-commerce-naturalization", "state-commerce-regulation-needed"):
        "regulate_commerce_with_foreign_nations_and_states",
    ("tool-spec-commerce-naturalization", "state-naturalization-rule-question"):
        "establish_uniform_rule_of_naturalization",
    ("tool-spec-commerce-naturalization", "state-bankruptcy-law-question"):
        "establish_uniform_bankruptcy_laws",
    ("tool-spec-post-office-science-tribunals", "state-mail-routes-question"):
        "establish_post_offices_and_post_roads",
    ("tool-spec-post-office-science-tribunals", "state-author-invention-rights"):
        "secure_exclusive_rights_for_writings_and_discoveries",
    ("tool-spec-post-office-science-tribunals", "state-lower-court-creation"):
        "constitute_tribunals_inferior_to_supreme_court",
    ("tool-spec-piracies-war", "state-high-seas-offence"):
        "define_and_punish_piracies_and_felonies",
    ("tool-spec-piracies-war", "state-war-declaration-needed"):
        "declare_war_grant_letters_of_marque",
    ("tool-spec-piracies-war", "state-capture-rules-question"):
        "make_rules_concerning_captures",
    ("tool-spec-armies-navy", "state-army-being-raised"):
        "raise_and_support_armies_within_two_year_terms",
    ("tool-spec-armies-navy", "state-naval-force-needed"):
        "provide_and_maintain_a_navy",
    ("tool-spec-armies-navy", "state-forces-discipline-rules"):
        "make_rules_for_government_of_forces",
    ("tool-spec-habeas-attainder", "state-suspension-request-pending"):
        "suspend_habeas_only_rebellion_or_invasion",
    ("tool-spec-habeas-attainder", "state-punishment-law-proposed"):
        "pass_no_bill_of_attainder",
    ("tool-spec-habeas-attainder", "state-retroactive-law-proposed"):
        "pass_no_ex_post_facto_law",
    # Real sourced procedure specs (R2 M2 batch 18): derived from verbatim
    # public-domain excerpts embedded in the spec files under specs/.
    ("tool-spec-militia-organization", "state-insurrection-or-invasion"):
        "provide_for_calling_forth_militia",
    ("tool-spec-militia-organization", "state-militia-organization-needed"):
        "provide_for_organizing_arming_disciplining_militia",
    ("tool-spec-militia-organization", "state-officer-appointment-reserved"):
        "reserve_officer_appointments_to_states",
    ("tool-spec-district-necessary-proper", "state-seat-of-government-question"):
        "exercise_exclusive_legislation_over_district",
    ("tool-spec-district-necessary-proper", "state-purchased-place-erection"):
        "exercise_like_authority_over_purchased_places",
    ("tool-spec-district-necessary-proper", "state-implied-powers-question"):
        "make_all_laws_necessary_and_proper",
    ("tool-spec-capitation-exports-preference", "state-capitation-tax-proposed"):
        "lay_capitation_only_in_proportion_to_census",
    ("tool-spec-capitation-exports-preference", "state-export-duty-proposed"):
        "lay_no_tax_or_duty_on_exports",
    ("tool-spec-capitation-exports-preference", "state-port-preference-question"):
        "give_no_port_preference_in_commerce_regulation",
    ("tool-spec-appropriations-titles", "state-treasury-drawal-pending"):
        "draw_money_only_by_appropriation",
    ("tool-spec-appropriations-titles", "state-expenditure-account-question"):
        "publish_statement_of_receipts_and_expenditures",
    ("tool-spec-appropriations-titles", "state-foreign-gift-offered"):
        "accept_no_foreign_present_without_consent",
    ("tool-spec-state-treaties-coinage", "state-state-treaty-proposed"):
        "no_state_treaty_alliance_or_confederation",
    ("tool-spec-state-treaties-coinage", "state-state-coinage-proposal"):
        "no_state_coin_money_or_bills_of_credit",
    ("tool-spec-state-treaties-coinage", "state-contract-impairment-proposed"):
        "no_law_impairing_obligation_of_contracts",
    ("tool-spec-state-tonnage-compacts", "state-import-duty-without-consent"):
        "lay_no_imposts_or_duties_without_congress_consent",
    ("tool-spec-state-tonnage-compacts", "state-tonnage-duty-question"):
        "no_duty_of_tonnage_without_congress_consent",
    ("tool-spec-state-tonnage-compacts", "state-interstate-compact-proposed"):
        "no_agreement_or_compact_without_congress_consent",
    # Real sourced procedure specs (R2 M2 batch 19): derived from verbatim
    # public-domain excerpts embedded in the spec files under specs/.
    ("tool-spec-elections-time-manner", "state-election-regulations-question"):
        "prescribe_election_regulations_in_each_state",
    ("tool-spec-elections-time-manner", "state-congress-alteration-question"):
        "congress_may_make_or_alter_regulations",
    ("tool-spec-elections-time-manner", "state-congressional-meeting-scheduling"):
        "assemble_at_least_once_every_year",
    ("tool-spec-impeachment-removal", "state-conviction-treason"):
        "remove_on_impeachment_conviction_treason",
    ("tool-spec-impeachment-removal", "state-conviction-bribery"):
        "remove_on_impeachment_conviction_bribery",
    ("tool-spec-impeachment-removal", "state-conviction-other-high-crimes"):
        "remove_on_impeachment_conviction_high_crimes_misdemeanors",
    ("tool-spec-judicial-power-tenure", "state-court-establishment-question"):
        "vest_judicial_power_one_supreme_and_inferior_courts",
    ("tool-spec-judicial-power-tenure", "state-judge-tenure-question"):
        "hold_office_during_good_behaviour",
    ("tool-spec-judicial-power-tenure", "state-judge-compensation-cut-proposed"):
        "not_diminish_compensation_during_tenure",
    ("tool-spec-treason", "state-treason-definition-question"):
        "treason_only_levying_war_or_aiding_enemies",
    ("tool-spec-treason", "state-treason-conviction-pending"):
        "convict_only_two_witnesses_same_overt_act",
    ("tool-spec-treason", "state-treason-punishment-bill"):
        "no_corruption_of_blood_forfeiture_except_life",
    ("tool-spec-new-states-territory", "state-new-state-admission-proposed"):
        "admit_new_states_by_congress",
    ("tool-spec-new-states-territory", "state-intra-jurisdiction-formation"):
        "no_new_state_within_jurisdiction_without_consent",
    ("tool-spec-new-states-territory", "state-territory-rules-question"):
        "dispose_and_make_needful_rules_for_territory",
    ("tool-spec-guarantee-protection", "state-republican-form-question"):
        "guarantee_republican_form_of_government",
    ("tool-spec-guarantee-protection", "state-invasion-threat"):
        "protect_state_against_invasion",
    ("tool-spec-guarantee-protection", "state-domestic-violence-application"):
        "suppress_domestic_violence_on_application",
    # Real sourced procedure specs (R2 M2 batch 20): derived from verbatim
    # public-domain excerpts embedded in the spec files under specs/.
    ("tool-spec-senator-qualifications", "state-senate-age-question"):
        "require_age_thirty_years",
    ("tool-spec-senator-qualifications", "state-citizenship-duration-question"):
        "require_nine_years_a_citizen",
    ("tool-spec-senator-qualifications", "state-residency-at-election-question"):
        "require_inhabitant_of_state",
    ("tool-spec-full-faith-credit", "state-records-recognition-question"):
        "give_full_faith_and_credit",
    ("tool-spec-full-faith-credit", "state-proof-manner-question"):
        "prescribe_manner_of_proof_by_general_laws",
    ("tool-spec-full-faith-credit", "state-effect-thereof-question"):
        "prescribe_effect_thereof_by_general_laws",
    ("tool-spec-representation-enumeration", "state-representation-ratio-question"):
        "limit_one_for_every_thirty_thousand",
    ("tool-spec-representation-enumeration", "state-first-census-scheduling"):
        "enumerate_within_three_years_of_first_meeting",
    ("tool-spec-representation-enumeration", "state-decennial-census-question"):
        "enumerate_every_ten_years_by_law",
    ("tool-spec-executive-qualifications", "state-executive-eligibility-question"):
        "require_natural_born_thirty_five_fourteen",
    ("tool-spec-executive-qualifications", "state-inauguration-pending"):
        "take_oath_or_affirmation_before_execution",
    ("tool-spec-executive-qualifications", "state-executive-compensation-adjustment"):
        "compensation_fixed_during_elected_period",
    ("tool-spec-interstate-fugitives", "state-fugitive-found-elsewhere"):
        "deliver_up_on_demand_of_fled_state",
    ("tool-spec-interstate-fugitives", "state-delivery-in-progress"):
        "remove_to_state_having_jurisdiction",
    ("tool-spec-interstate-fugitives", "state-service-claim-crossing-states"):
        "deliver_up_on_claim_of_party",
    ("tool-spec-office-incompatibility", "state-created-office-appointment"):
        "ineligible_new_created_office",
    ("tool-spec-office-incompatibility", "state-emoluments-enlarged-during-term"):
        "ineligible_emoluments_encreased",
    ("tool-spec-office-incompatibility", "state-officeholder-seeking-seat"):
        "not_member_during_continuance_in_office",
    # Real sourced procedure specs (R2 M2 batch 21): derived from verbatim
    # public-domain excerpts embedded in the spec files under specs/.
    ("tool-spec-recess-appointments", "state-recess-vacancy-open"):
        "fill_up_vacancies_during_recess",
    ("tool-spec-recess-appointments", "state-recess-commission-to-issue"):
        "grant_commissions",
    ("tool-spec-recess-appointments", "state-commission-term-question"):
        "expire_at_end_of_next_session",
    ("tool-spec-jury-trial-venue", "state-criminal-trial-mode-question"):
        "trial_by_jury_except_impeachment",
    ("tool-spec-jury-trial-venue", "state-trial-venue-question"):
        "hold_trial_in_state_where_committed",
    ("tool-spec-jury-trial-venue", "state-crime-outside-any-state"):
        "trial_at_place_congress_directed",
    ("tool-spec-treason-punishment", "state-treason-convicted-punishment"):
        "congress_declares_punishment_of_treason",
    ("tool-spec-treason-punishment", "state-attainder-consequences"):
        "attainder_no_corruption_of_blood",
    ("tool-spec-treason-punishment", "state-forfeiture-scope-question"):
        "forfeiture_only_during_life_of_person_attainted",
    ("tool-spec-privileges-immunities", "state-citizen-entering-another-state"):
        "entitled_to_all_privileges_and_immunities",
    ("tool-spec-privileges-immunities", "state-entitlement-holder-question"):
        "citizens_of_each_state_entitled",
    ("tool-spec-privileges-immunities", "state-several-states-treatment-question"):
        "privileges_of_citizens_in_several_states",
    ("tool-spec-ratification", "state-ratification-underway"):
        "ratification_by_conventions_of_states",
    ("tool-spec-ratification", "state-establishment-threshold-question"):
        "nine_states_sufficient",
    ("tool-spec-ratification", "state-establishment-scope-question"):
        "establishment_between_ratifying_states",
    ("tool-spec-fifth-amendment-process", "state-capital-crime-charged"):
        "answer_only_on_grand_jury_indictment",
    ("tool-spec-fifth-amendment-process", "state-second-prosecution-same-offence"):
        "no_twice_in_jeopardy",
    ("tool-spec-fifth-amendment-process", "state-property-taken-for-public-use"):
        "just_compensation_required",
    # Real sourced procedure specs (R2 M2 batch 22, closing): derived from
    # verbatim public-domain excerpts embedded in the spec files.
    ("tool-spec-electors-voting-day", "state-electors-choosing-time-question"):
        "congress_may_determine_time_of_choosing_electors",
    ("tool-spec-electors-voting-day", "state-electors-votes-day-question"):
        "congress_may_determine_day_of_giving_votes",
    ("tool-spec-electors-voting-day", "state-votes-day-uniformity-question"):
        "same_day_throughout_the_united_states",
    ("tool-spec-sixth-amendment-trial", "state-criminal-prosecution-commenced"):
        "speedy_and_public_trial_right",
    ("tool-spec-sixth-amendment-trial", "state-jury-district-selection-question"):
        "impartial_jury_of_state_and_district",
    ("tool-spec-sixth-amendment-trial", "state-accused-defence-preparation"):
        "assistance_of_counsel_for_defence",
}


def label_tool(case: Mapping) -> str:
    """Correct next tool per the rule table; gold must sit in vocabulary."""
    key = (case["spec_id"], case["state"])
    if key not in TOOL_RULE_TABLE:
        raise ValueError(f"no rule-table entry for {key}")
    tool = TOOL_RULE_TABLE[key]
    vocab = case["vocabulary"]
    if len(vocab) < 2:
        raise ValueError("tool vocabulary must have >= 2 entries")
    if tool not in vocab:
        raise ValueError(f"rule-table tool {tool!r} not in declared vocabulary")
    if case["distractor_tool"] not in vocab:
        raise ValueError("declared distractor must be in the vocabulary")
    if case["distractor_tool"] == tool:
        raise ValueError("distractor must differ from the gold tool")
    return tool


# --- kappa ---------------------------------------------------------------

def cohens_kappa(labels1: Sequence[str], labels2: Sequence[str]) -> float:
    """Cohen's kappa over paired labels (equal-length, non-empty).

    Pure integer counts; the float division happens once at the end.
    kappa = (p_o - p_e) / (1 - p_e); perfect agreement -> 1.0; defined
    only when 1 - p_e > 0 (degenerate single-class pairs return 1.0 when
    both labelers agree unanimously on one class — p_e = 1 conventionally
    resolves to perfect agreement).
    """
    if len(labels1) != len(labels2):
        raise ValueError("paired label lists must have equal length")
    if not labels1:
        raise ValueError("kappa needs at least one paired label")
    classes = sorted(set(labels1) | set(labels2))
    n = len(labels1)
    po = sum(1 for a, b in zip(labels1, labels2) if a == b) / n
    pe = 0.0
    for c in classes:
        pe += (sum(1 for x in labels1 if x == c) / n) * (
            sum(1 for x in labels2 if x == c) / n
        )
    if pe == 1.0:
        return 1.0
    return (po - pe) / (1 - pe)


def exact_cost_fraction(dist: Sequence[Mapping[str, int]]) -> Fraction:
    """Fraction-valued exact cost (for callers needing rationals)."""
    return Fraction(
        sum(
            _strict_int(e["cost"], "cost") * _strict_int(e["weight"], "weight")
            for e in dist
        )
    )
