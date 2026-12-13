"""A whole PDF, of any size: the browser sends it in slices, the server reads it once."""
import pathlib

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Conversation, PendingUpload

User = get_user_model()
FIXTURES = pathlib.Path(__file__).parent / "tests_fixtures"
PASSWORD = "Fmty-2026-strong"


class ChunkedUploadTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="uploader@example.com", password=PASSWORD, name="آلاء"
        )
        self.client.force_login(self.user)
        self.pdf = (FIXTURES / "lesson.pdf").read_bytes()
        self.conversation = Conversation.objects.create(owner=self.user, title="درس")

    def start(self, total=None):
        response = self.client.post(
            reverse("lakhli_upload_create"),
            data={"filename": "lesson.pdf", "total_bytes": total or len(self.pdf)},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        return response.json()

    def send(self, token, blob, offset):
        return self.client.post(
            reverse("lakhli_upload_chunk", args=[token]) + f"?offset={offset}",
            data=blob,
            content_type="application/octet-stream",
        )

    def test_two_uploads_in_a_row_get_different_tokens(self):
        """The token default has to be a callable, or the second upload of the day dies."""
        first = self.start()
        second = self.start()
        self.assertNotEqual(first["upload_id"], second["upload_id"])

    def test_a_pdf_arrives_in_pieces_and_is_summarised(self):
        created = self.start()
        token = created["upload_id"]
        size = created["chunk_size"]
        self.assertGreater(size, 0)

        offset = 0
        while offset < len(self.pdf):
            piece = self.pdf[offset:offset + size]
            response = self.send(token, piece, offset)
            self.assertEqual(response.status_code, 200, response.content)
            offset = response.json()["received"]
        self.assertEqual(offset, len(self.pdf))

        response = self.client.post(
            reverse("lakhli_messages", args=[self.conversation.pk]),
            data={"upload_id": token},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        reply = response.json()["reply"]["text"]
        self.assertTrue(reply.strip())

        # the bytes and the row are gone once the file has been read
        self.assertFalse(PendingUpload.objects.filter(token=token).exists())

    def test_an_incomplete_upload_is_not_read(self):
        created = self.start()
        token = created["upload_id"]
        self.send(token, self.pdf[:100], 0)
        response = self.client.post(
            reverse("lakhli_messages", args=[self.conversation.pk]),
            data={"upload_id": token},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"], "upload_incomplete")

    def test_a_slice_out_of_order_is_refused(self):
        created = self.start()
        token = created["upload_id"]
        response = self.send(token, self.pdf[:50], 500)
        self.assertEqual(response.status_code, 409)

    def test_someone_elses_upload_is_not_reachable(self):
        created = self.start()
        other = User.objects.create_user(email="other@example.com", password=PASSWORD, name="حد")
        self.client.force_login(other)
        response = self.send(created["upload_id"], self.pdf[:10], 0)
        self.assertEqual(response.status_code, 404)

    def test_a_slice_is_small_enough_for_a_slow_phone(self):
        """A stalled 2 MB body is cut off by the host; slices have to stay far below it."""
        created = self.start()
        self.assertLessEqual(created["chunk_size"], 256 * 1024)

    def test_a_body_that_stops_arriving_is_answered_not_crashed(self):
        """The host cuts a stalled body off; the browser needs the offset back, not a 500."""
        from unittest import mock

        from django.http.request import UnreadablePostError

        created = self.start()
        token = created["upload_id"]
        with mock.patch(
            "django.http.request.HttpRequest.body", new_callable=mock.PropertyMock
        ) as body:
            body.side_effect = UnreadablePostError("timeout during read(262144) on wsgi.input")
            response = self.send(token, b"", 0)
        self.assertEqual(response.status_code, 408, response.content)
        payload = response.json()
        self.assertEqual(payload["error"], "chunk_incomplete")
        self.assertEqual(payload["received"], 0)
