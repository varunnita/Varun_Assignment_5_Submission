/* jQuery AJAX login handler */

(function ($) {
  "use strict";

  $(function () {
    const $form = $("#loginForm");
    const $alert = $("#loginAlert");
    const $submitBtn = $("#loginSubmitBtn");
    let submitting = false;

    $form.on("submit", function (e) {
      e.preventDefault();
      if (submitting) {
        return;
      }

      const email = ($("#email").val() || "").trim();
      const password = $("#password").val() || "";

      if (!email || !password) {
        window.LeaveUI.showAlert($alert, "Please enter both email and password.", "danger");
        return;
      }

      submitting = true;
      $alert.addClass("d-none");
      window.LeaveUI.setButtonLoading($submitBtn, true, "Signing in...");

      $.ajax({
        url: "/auth/login",
        type: "POST",
        contentType: "application/json",
        data: JSON.stringify({ email: email, password: password }),
      })
        .done(function (res) {
          window.LeaveUI.showAlert($alert, "Login successful! Redirecting...", "success");
          window.location.href = (res && res.redirect) || "/dashboard";
        })
        .fail(function (jqXHR) {
          const msg =
            (jqXHR.responseJSON && jqXHR.responseJSON.error) ||
            "Invalid email or password.";
          window.LeaveUI.showAlert($alert, msg, "danger");
          submitting = false;
          window.LeaveUI.setButtonLoading($submitBtn, false);
        });
    });
  });
})(jQuery);
