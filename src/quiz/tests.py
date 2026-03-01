from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from classroom.models import Classroom, Enrollment
from content.models import Chunk, Document, LearningObjective
from quiz.models import Attempt, Question
from quiz.services import _create_question, calculate_student_metrics, create_exam_session, is_exam_unlocked


class ExamGatingTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(
            email="teacher@liverpool.ac.uk",
            password="safe-password-123",
            role=User.Role.TEACHER,
        )
        self.student = User.objects.create_user(email="student@liverpool.ac.uk", role=User.Role.STUDENT)
        self.classroom = Classroom.objects.create(
            owner=self.teacher,
            name="Maths",
            allowed_domains=["liverpool.ac.uk"],
            exam_threshold_accuracy=70,
            exam_threshold_coverage=80,
        )
        Enrollment.objects.create(classroom=self.classroom, student=self.student)
        self.obj1 = LearningObjective.objects.create(classroom=self.classroom, objective="Algebra basics")
        self.obj2 = LearningObjective.objects.create(classroom=self.classroom, objective="Graph interpretation")
        self.q1 = Question.objects.create(
            classroom=self.classroom,
            objective=self.obj1,
            stem="Q1",
            option_a="A",
            option_b="B",
            option_c="C",
            option_d="D",
            option_e="E",
            correct_option="A",
            explanation="Because",
            generation_hash="q1",
        )
        self.q2 = Question.objects.create(
            classroom=self.classroom,
            objective=self.obj2,
            stem="Q2",
            option_a="A",
            option_b="B",
            option_c="C",
            option_d="D",
            option_e="E",
            correct_option="A",
            explanation="Because",
            generation_hash="q2",
        )

    def test_exam_unlock_needs_coverage_and_accuracy(self):
        Attempt.objects.create(
            student=self.student,
            classroom=self.classroom,
            question=self.q1,
            selected_option="A",
            is_correct=True,
            focus_loss_count=0,
        )
        metrics = calculate_student_metrics(self.student, self.classroom)
        self.assertEqual(metrics["coverage"], 50.0)
        self.assertEqual(metrics["focus_score"], 100.0)
        self.assertFalse(is_exam_unlocked(self.student, self.classroom))

        Attempt.objects.create(
            student=self.student,
            classroom=self.classroom,
            question=self.q2,
            selected_option="A",
            is_correct=True,
            focus_loss_count=1,
        )
        metrics = calculate_student_metrics(self.student, self.classroom)
        self.assertEqual(metrics["focus_score"], 50.0)
        self.assertTrue(is_exam_unlocked(self.student, self.classroom))


class QuestionReuseTests(TestCase):
    @patch("quiz.services._generate_mcq_from_openai")
    def test_generation_hash_reuses_existing_question(self, mock_gen):
        teacher = User.objects.create_user(
            email="teacher2@liverpool.ac.uk",
            password="safe-password-123",
            role=User.Role.TEACHER,
        )
        classroom = Classroom.objects.create(owner=teacher, name="Physics", allowed_domains=["liverpool.ac.uk"])
        document = Document.objects.create(
            classroom=classroom,
            uploaded_by=teacher,
            file_type=Document.FileType.TXT,
            file="classroom_1/a.txt",
        )
        chunk = Chunk.objects.create(document=document, index=0, text="Force and mass", token_count=3)
        objective = LearningObjective.objects.create(classroom=classroom, source_document=document, objective="Understand force")

        mock_gen.return_value = {
            "stem": "What is force?",
            "options": ["A push", "A color", "A smell", "A city", "A time"],
            "correct_index": 0,
            "explanation": "Force is a push or pull.",
        }

        first = _create_question(classroom, objective, [chunk])
        second = _create_question(classroom, objective, [chunk])
        self.assertIsNotNone(first)
        self.assertEqual(first.id, second.id)


class ExamGenerationBoundTests(TestCase):
    @patch("quiz.services._create_question")
    def test_exam_generation_attempts_are_bounded(self, mock_create_question):
        teacher = User.objects.create_user(
            email="teacher3@liverpool.ac.uk",
            password="safe-password-123",
            role=User.Role.TEACHER,
        )
        student = User.objects.create_user(email="student3@liverpool.ac.uk", role=User.Role.STUDENT)
        classroom = Classroom.objects.create(
            owner=teacher,
            name="Long Exam",
            allowed_domains=["liverpool.ac.uk"],
            exam_question_count=20,
        )
        Enrollment.objects.create(classroom=classroom, student=student)

        seed_question = Question.objects.create(
            classroom=classroom,
            stem="Seed question",
            option_a="A",
            option_b="B",
            option_c="C",
            option_d="D",
            option_e="E",
            correct_option="A",
            explanation="Because",
            generation_hash="seed-q",
        )
        mock_create_question.return_value = seed_question

        session = create_exam_session(student, classroom)

        self.assertLessEqual(mock_create_question.call_count, 6)
        self.assertLessEqual(session.session_questions.count(), classroom.exam_question_count)


class PracticeSubmitViewTests(TestCase):
    def test_submit_returns_feedback_with_explanation(self):
        teacher = User.objects.create_user(
            email="teacher4@liverpool.ac.uk",
            password="safe-password-123",
            role=User.Role.TEACHER,
        )
        student = User.objects.create_user(email="student4@liverpool.ac.uk", role=User.Role.STUDENT)
        classroom = Classroom.objects.create(owner=teacher, name="Practice View", allowed_domains=["liverpool.ac.uk"])
        Enrollment.objects.create(classroom=classroom, student=student)
        question = Question.objects.create(
            classroom=classroom,
            stem="What is 2+2?",
            option_a="4",
            option_b="3",
            option_c="5",
            option_d="22",
            option_e="None",
            correct_option="A",
            explanation="2+2 equals 4.",
            generation_hash="practice-view-q",
        )

        self.client.force_login(student)
        response = self.client.post(
            reverse("quiz:practice_submit", args=[classroom.slug]),
            data={
                "question_id": question.id,
                "selected_option": "A",
                "response_time_ms": "150",
                "focus_loss_count": "1",
            },
        )
        self.assertEqual(response.status_code, 200)
        body = response.content.decode("utf-8")
        self.assertIn("Feedback", body)
        self.assertIn("2+2 equals 4.", body)
        attempt = Attempt.objects.get(student=student, classroom=classroom, question=question)
        self.assertEqual(attempt.focus_loss_count, 1)
