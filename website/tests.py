from django.test import TestCase
from django.urls import reverse


class PlatformViewTests(TestCase):
	def test_platform_page_renders(self):
		resp = self.client.get(reverse('website:platform'))
		self.assertEqual(resp.status_code, 200)
		self.assertTemplateUsed(resp, 'website/platform.html')
