from axes.models import AccessAttempt
from django.http import HttpResponse
from django.test import RequestFactory, TestCase, override_settings
from django.utils.timezone import now
from graphql import GraphQLError

from core.middleware import DefaultAxesAttributesMiddleware
from core.schema import check_lockout

PROXY = "172.18.0.4"
CLIENT = "41.202.1.2"


def client_ip(request):
    return request.META.get("HTTP_X_REAL_IP") or request.META.get("REMOTE_ADDR")


@override_settings(
    AXES_CLIENT_IP_CALLABLE=client_ip,
    AXES_LOCKOUT_PARAMETERS=[["username", "ip_address"]],
    AXES_FAILURE_LIMIT=5,
)
class LockoutClientAddressTest(TestCase):
    """The pre-login lockout check counts the account and the client address
    axes records, not the proxy address nor an empty username."""

    def setUp(self):
        AccessAttempt.objects.create(
            username="agent1",
            ip_address=CLIENT,
            user_agent="",
            get_data="",
            post_data="",
            http_accept="",
            path_info="/api/graphql",
            failures_since_start=5,
            attempt_time=now(),
        )

    def _request(self):
        request = RequestFactory().post(
            "/api/graphql", REMOTE_ADDR=PROXY, HTTP_X_REAL_IP=CLIENT
        )
        DefaultAxesAttributesMiddleware(lambda r: HttpResponse())(request)
        return request

    def test_the_request_carries_the_client_address(self):
        self.assertEqual(self._request().axes_ip_address, CLIENT)

    def test_a_locked_account_is_refused_from_its_client_address(self):
        with self.assertRaises(GraphQLError):
            check_lockout(self._request(), {"username": "agent1"})

    def test_another_account_from_the_same_address_is_not_refused(self):
        check_lockout(self._request(), {"username": "agent2"})
