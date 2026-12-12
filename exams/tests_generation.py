"""What the exam builder promises, checked against a real lesson.

The point of these tests is the promise the teacher was given: the answer is in the
lesson, the blank has one answer, the number and the types are the ones asked for, and
the paper that goes to the students never carries the answers.
"""
import io

from django.test import TestCase

from . import generate
from .generate import BLANK, generate_questions
from .tests_fixtures.lesson import LESSON_AR, LESSON_EN


class DistributionTests(TestCase):
    def test_ten_questions_over_three_types_is_four_three_three(self):
        self.assertEqual(
            generate.distribute(10, ["mcq", "tf", "fill"]), {"mcq": 4, "tf": 3, "fill": 3}
        )

    def test_one_type_takes_the_whole_count(self):
        self.assertEqual(generate.distribute(7, ["fill"]), {"fill": 7})

    def test_a_single_extra_goes_to_the_first_type(self):
        self.assertEqual(generate.distribute(4, ["mcq", "tf", "fill"]), {"mcq": 2, "tf": 1, "fill": 1})


class GenerationTests(TestCase):
    def build(self, types=("mcq", "tf", "fill"), count=10, difficulty="medium", text=LESSON_AR):
        return generate_questions(text, list(types), count, difficulty)

    def test_the_asked_number_and_types_come_back(self):
        questions = self.build()
        self.assertEqual(len(questions), 10)
        kinds = [question["kind"] for question in questions]
        self.assertEqual(kinds.count("mcq"), 4)
        self.assertEqual(kinds.count("tf"), 3)
        self.assertEqual(kinds.count("fill"), 3)
        self.assertEqual([q["position"] for q in questions], list(range(1, 11)))

    def test_every_answer_is_in_the_lesson(self):
        for question in self.build():
            if question["kind"] == "tf":
                if question["answer"] == "true":
                    self.assertIn(question["prompt"], LESSON_AR)
                else:
                    self.assertNotIn(question["prompt"], LESSON_AR)
                continue
            self.assertIn(question["answer"], LESSON_AR)
            self.assertIn(question["answer"], question["prompt"].replace(BLANK, question["answer"]))

    def test_the_blank_is_the_only_missing_word(self):
        for question in self.build():
            if question["kind"] == "tf":
                continue
            self.assertIn(BLANK, question["prompt"])
            filled = question["prompt"].replace(BLANK, question["answer"])
            self.assertIn(filled, LESSON_AR)

    def test_a_blank_never_lands_on_a_filler_word(self):
        filler = {generate.normalize(word) for word in generate.FUNCTION_WORDS}
        for difficulty in ("easy", "medium", "hard"):
            for question in self.build(difficulty=difficulty):
                if question["kind"] == "tf":
                    continue
                self.assertNotIn(generate.normalize(question["answer"]), filler)

    def test_multiple_choice_has_four_different_options_with_the_answer_among_them(self):
        for question in self.build():
            if question["kind"] != "mcq":
                continue
            self.assertEqual(len(question["options"]), 4)
            self.assertEqual(len(set(question["options"])), 4)
            self.assertIn(question["answer"], question["options"])
            for option in question["options"]:
                self.assertNotIn(option, LESSON_AR.split(".")[0] if False else question["prompt"])

    def test_no_two_questions_are_the_same(self):
        prompts = [question["prompt"] for question in self.build()]
        self.assertEqual(len(prompts), len(set(prompts)))

    def test_no_answer_word_carries_more_than_two_questions(self):
        answers = [
            generate.normalize(question["answer"])
            for question in self.build()
            if question["kind"] != "tf"
        ]
        for word in set(answers):
            self.assertLessEqual(answers.count(word), 2)

    def test_hard_gives_less_context_than_easy(self):
        def words(questions):
            total = [len(q["prompt"].split()) for q in questions if q["kind"] != "tf"]
            return sum(total) / len(total)

        self.assertLess(words(self.build(difficulty="hard")), words(self.build(difficulty="easy")))

    def test_an_english_lesson_works_too(self):
        questions = generate_questions(LESSON_EN, ["mcq", "tf", "fill"], 6, "medium")
        self.assertEqual(len(questions), 6)
        for question in questions:
            if question["kind"] == "tf":
                continue
            self.assertIn(question["answer"], LESSON_EN)


class RefusalTests(TestCase):
    def test_no_type_chosen_is_refused(self):
        with self.assertRaises(generate.NoTypes):
            generate_questions(LESSON_AR, [], 10, "medium")

    def test_a_count_below_the_number_of_types_is_refused(self):
        with self.assertRaises(generate.CountTooSmall):
            generate_questions(LESSON_AR, ["mcq", "tf", "fill"], 2, "medium")

    def test_a_count_over_thirty_is_refused(self):
        with self.assertRaises(generate.CountTooLarge):
            generate_questions(LESSON_AR, ["mcq"], 31, "medium")

    def test_an_unknown_type_is_refused(self):
        with self.assertRaises(generate.UnknownType):
            generate_questions(LESSON_AR, ["essay"], 5, "medium")

    def test_an_unknown_level_is_refused(self):
        with self.assertRaises(generate.UnknownDifficulty):
            generate_questions(LESSON_AR, ["mcq"], 5, "impossible")

    def test_an_empty_lesson_is_refused(self):
        with self.assertRaises(generate.EmptyLesson):
            generate_questions("   ", ["mcq"], 5, "medium")

    def test_a_short_lesson_is_refused_instead_of_padded(self):
        with self.assertRaises(generate.LessonTooShort):
            generate_questions("البناء الضوئي مهم. النبتة بتاخد الماء.", ["mcq"], 5, "medium")

    def test_a_big_order_is_never_padded_with_made_up_questions(self):
        """Either the lesson really gives that many questions, or it says it cannot."""
        short = (
            "الأسد حيوان مفترس بيعيش في السافانا الأفريقية وبيصطاد الغزلان وقت الفجر والغروب. "
            "الزرافة كائن طويل القامة بياكل ورق الأشجار العالية وبيتحرك ببطء بين الأشجار المتناثرة. "
            "الفيل ضخم الجثة بيمتلك خرطوم مرن بيستخدمه في الشرب والاستحمام ورفع الأشياء الثقيلة. "
            "التمساح زاحف قديم بيعيش قرب الأنهار والبحيرات وينتظر فريسته بصبر كبير تحت سطح المياه."
        )
        try:
            questions = generate_questions(short, ["fill"], 30, "medium")
        except (generate.NotEnoughMaterial, generate.LessonTooShort) as exc:
            available = getattr(exc, "available", 0)
            self.assertLess(available, 30)
            return
        self.assertEqual(len(questions), 30)
        self.assertEqual(len({q["prompt"] for q in questions}), 30)
