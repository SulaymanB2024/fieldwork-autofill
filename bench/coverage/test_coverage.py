"""Offline regressions for the inventory reconciliation and descriptive classifier."""

from collections import Counter
from copy import deepcopy
import unittest

if __package__:
    from .calculate import (ACADEMIC, analyze_form, calculate, distribution,
                            intervention, overlap)
    from .topics import classify, classify_form, PANEL_OF, PANELS
else:
    from calculate import (ACADEMIC, analyze_form, calculate, distribution,
                           intervention, overlap)
    from topics import classify, classify_form, PANEL_OF, PANELS


def field(label, kind="text", *, required=True, category="review", **options):
    return dict(label=label, type=kind, required=required, category=category, **options)


def sample():
    fields = [
        field("Name",category="known",key="fullName",expected="hidden",uid="1"),
        field("Résumé", "file",category="file",key="file",uid="2"),
        field("Open to relocation?", "radio",key="review",uid="3"),
        field("Cover letter", "file",category="file",required=False,key="file",uid="4"),
        field("Explain a project", "textarea",category="essay",required=False,key="essay",uid="5"),
    ]
    row = dict(page_id="example",site="example",employer="example",status="ran",
               knownByField=[dict(uid="1",key="fullName",required=True,status="blank")],
               requiredGaps=[dict(label=f["label"],key=f["key"],category=f["category"],
                                   status="blank" if f["category"]=="known" else "untouched")
                             for f in reversed(fields) if f["required"]])
    return fields,row


class Topics(unittest.TestCase):
    def experiment(self,label,kind="text",**options):
        return classify_form([field(label,kind,**options)])[0]["experiment"]

    def test_only_dedicated_files(self):
        for label in ("Résumé / CV*", "Curriculum Vitae", "Please upload your most recent résumé here"):
            self.assertEqual(classify(field(label,"file")), "resume")
        for label in ("Resume and portfolio", "Resume and Cover Letter", "Cover letter",
                      "Unofficial transcript", "Upload file", "Link to résumé"):
            self.assertNotEqual(classify(field(label,"file")), "resume")
        self.assertNotEqual(classify("Upload resume"),"resume")
        self.assertEqual(classify(dict(category="file",label="CV")), "resume")

    def test_ambiguous_files(self):
        files = [field("Resume","file"),field("CV","file")]
        self.assertEqual([f["topic"] for f in classify_form(files)],["ambiguous_resume"]*2)
        files[0]["required"] = False
        self.assertEqual(classify_form(files)[1]["topic"],"resume")

    def test_repeated_is_not_deduplicated(self):
        fs = classify_form([field("Open to relocation?","radio")]*2)
        self.assertEqual(len(fs),2)
        for i,f in enumerate(fs):
            self.assertEqual(i,f["index"])
            self.assertIn("repeated_label",f["flags"])
            self.assertIsNone(f["experiment"])

    def test_ambiguous_record_and_source_precedence(self):
        self.assertEqual(classify("Start Date?"),"ambiguous_record")
        self.assertEqual(classify("Legal Status"),"other")
        self.assertEqual(classify("Education History"),"ambiguous_record")
        self.assertEqual(classify(field("Education History",category="known")),"known")
        self.assertEqual(classify(field("How did you hear about us?",category="essay")),"essay")
        self.assertEqual(classify("Unknown request"),"other")
        self.assertEqual(classify({"kind":"radio","label":"Which time zone or salary do you prefer?"}),
                         "compensation")

    def test_reference_scope_and_optional(self):
        fs = classify_form([
            field("Please provide contact information for two references",required=False),
            field("Full name"),field("Phone number"),field("What is your GPA scale?"),
            field("Full name"),field("Your URLs [OPTIONAL]"),
        ])
        self.assertEqual([x["index"] for x in fs if x["topic"]=="third_party_contact" and x["required"]],
                         [1,2])
        self.assertEqual(fs[3]["topic"],"grade_scale")
        self.assertIn("required_optional_conflict",fs[5]["flags"])
        self.assertIsNone(self.experiment("Open to Relocation?", "radio",required=False))

    def test_choices_are_separate(self):
        for label,topic in [
            ("Do you have a relative employed here?", "family_employment"),
            ("Please list relatives working for us", "employer_ties"),
            ("How did you hear about this job?", "discovery_source"),
            ("Were you referred by an employee?", "referral"),
            ("Are you legally authorized to work here?", "authorization"),
            ("Do you require sponsorship?", "sponsorship"),
            ("Are you authorized to work here without sponsorship?", "combined_work_status"),
            ("If yes, please explain", "conditional_followup"),
            ("Will you consent to a background check?", "background_check"),
            ("I acknowledge the privacy terms", "attestation"),
            ("I agree to data processing", "consent"),
        ]:
            with self.subTest(label=label):
                self.assertEqual(classify(label),topic)

    def test_experiment_rejects_unsafe_or_composite_prompts(self):
        for label in [
            "Are you open to relocation and drug screening?",
            "Are you willing to start immediately? If so how old are you?",
            "Open to relocation? Only if authorized to work",
            "Open to relocation for your family member?",
            "I agree to relocate",
            "How did you hear about us? Who referred you?",
            "How did you hear about us or our family?",
            "Were you referred by an employee?",
            "How did you hear about us? Attach your passport",
            "Do you require a visa?", "Consent",
            "Are you currently enrolled in an accredited university?",
            "When can you start? Are you authorized to work?",
            "Is your GPA 3.0 or higher and your ranking above average?",
            "Preferred start date", "Start date?",
        ]:
            for kind in ("text","radio","combo"):
                with self.subTest(label=label,kind=kind):
                    self.assertIsNone(self.experiment(label,kind))

    def test_experiments_require_compatible_input_shapes(self):
        self.assertEqual(self.experiment("How did you hear about this role?"),"plain_source")
        self.assertEqual(self.experiment("Open to relocation?", "toggle"),"direct_binary")
        self.assertEqual(self.experiment("What is your earliest start date?","date"),"plain_start")
        self.assertIsNone(self.experiment("Open to relocation?","text"))
        self.assertIsNone(self.experiment("How did you hear about this role?",combo=True))
        self.assertEqual(self.experiment("Current year in school","combo"),"study_record")
        self.assertEqual(self.experiment("What degree and major are you pursuing?"),"study_pair")
        self.assertEqual(self.experiment("Is your expected graduation date in 2031 or later?", "radio"),
                         "study_comparison")

    def test_panel_topics_are_exclusive(self):
        self.assertEqual(sum(map(len,PANELS.values())),len(PANEL_OF))


class Workload(unittest.TestCase):
    def test_four_scenarios_ignore_optional(self):
        fields,row = sample()
        original = deepcopy(fields)
        result = analyze_form(fields,row)
        self.assertEqual(result["remaining"],dict(observed=3,observed_pdf=2,perfect=2,perfect_pdf=1))
        self.assertNotIn("hidden",str(result))
        self.assertEqual(fields,original)
        self.assertEqual(result["residual"][0]["index"],2)

    def test_known_misses_change_incremental_forms(self):
        fields,row = sample()
        f = analyze_form(fields,row)
        intervention_result = intervention([f],lambda x:x["experiment"]=="direct_binary")
        self.assertEqual(intervention_result["additional_zero_gap"],1)
        self.assertEqual(intervention_result["additional_if_known_misses_remain"],0)
        self.assertEqual(intervention([dict(f,residual=[])],lambda x:True)["additional_zero_gap"],0)

    def test_source_disagreement_refused(self):
        fields,row = sample()
        row["requiredGaps"].pop()
        with self.assertRaises(ValueError):
            analyze_form(fields,row)
        fields,row = sample()
        fields[1]["uid"] = fields[0]["uid"]
        with self.assertRaises(ValueError):
            analyze_form(fields,row)
        fields,row = sample()
        row["knownByField"][0]["key"] = "city"
        with self.assertRaises(ValueError):
            analyze_form(fields,row)

    def test_intersections_and_incremental_unions(self):
        fs = [dict(page_id=str(i), by_panel=dict(Counter(p))) for i,p in enumerate(("ab","abb","abc","c"))]
        ab = next(x for x in overlap(fs,"abc") if x["panels"]==["a","b"])
        self.assertEqual((ab["forms_with_both"],ab["only_these_two"]),(3,2))

    def test_distribution_counts_zeroes(self):
        stats = distribution([0,0,1,2,3,9])
        self.assertEqual((stats["zero_gap"],stats["median"],stats["p75"],stats["p95"]),(2,1.5,3,9))


class FrozenStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        result = calculate()
        cls.s, cls.forms = result["summary.json"],result["forms.json"]

    def test_source_regression(self):
        self.assertEqual(self.s["required"],1405)
        self.assertEqual(self.s["known_status"],dict(correct=637, blank=47,incorrect_or_unverified=4,
                                                     unobserved=9))
        self.assertEqual(self.s["residual_sources"],dict(review=546,essay=51,file=8))
        self.assertEqual(self.s["assumed_resume"],103)
        self.assertEqual(sum(self.s["recorded_gap_status"].values()),768)
        self.assertEqual(self.s["recorded_gap_status"]["unexpected"],6)
        self.assertEqual(self.s["known_misses"]["student_keys"]["controls"],
                         sum(m["key"] in ACADEMIC for f in self.forms for m in f["known_misses"]))

    def test_forms_and_controls_balance(self):
        self.assertEqual(len(self.forms),127)
        for key,n,zero in [("observed",768,6),("observed_pdf",665,18),("perfect",708,6),("perfect_pdf",605,18)]:
            self.assertEqual(self.s["scenarios"][key]["controls"],n)
            self.assertEqual(self.s["scenarios"][key]["zero_gap"],zero)
        self.assertEqual(sum(self.s["source_combinations"].values()),127)
        self.assertEqual(sum(x["controls"] for x in self.s["by_topic"]),605)
        self.assertEqual(sum(x["controls"] for x in self.s["by_panel"]),605)
        self.assertEqual(self.s["sensitivity"]["perfect_pdf_exclude_optional_conflicts"]["controls"],604)
        for f in self.forms:
            self.assertEqual(sum(f["by_panel"].values()),len(f["residual"]))
            self.assertEqual(sum(f["by_topic"].values()),len(f["residual"]))
            self.assertTrue(all(x["required"] for x in f["residual"]))

    def test_opportunities_disjoint_at_whole_form_level(self):
        singles = sum(s["additional_zero_gap"] for s in self.s["by_panel"])
        doubles = sum(s["only_these_two"] for s in self.s["overlap"])
        self.assertEqual(singles,sum(len(f["by_panel"])==1 for f in self.forms))
        self.assertEqual(doubles,sum(len(f["by_panel"])==2 for f in self.forms))
        self.assertEqual(self.s["narrow_unions"]["all_narrow"]["additional_zero_gap"],3)
        self.assertEqual(self.s["narrow_unions"]["study"]["additional_zero_gap"],0)
        self.assertEqual(len(self.s["singletons"]),10)


if __name__=="__main__":
    unittest.main()
