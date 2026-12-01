from locust import HttpUser, constant, task

LOOPBACK = "http://127.0.0.1:18765"


class LocalHealth(HttpUser):
    host = LOOPBACK
    wait_time = constant(1)

    def on_start(self):
        if self.host != LOOPBACK:
            raise ValueError("This fixture requires the fixed local loopback host")
        self.client.trust_env = False

    @task
    def health(self):
        with self.client.get("/health", allow_redirects=False, catch_response=True, timeout=2) as response:
            if response.status_code != 200 or response.text != "ok":
                response.failure("Unexpected local health response")
