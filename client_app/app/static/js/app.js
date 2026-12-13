/* Shared client utilities: CSRF setup, safe text rendering, alerts, and logout */

(function ($) {
  "use strict";

  const csrfToken = $('meta[name="csrf-token"]').attr("content") || "";

  $.ajaxSetup({
    beforeSend: function (xhr, settings) {
      if (!/^(GET|HEAD|OPTIONS|TRACE)$/i.test(settings.type) && !this.crossDomain) {
        xhr.setRequestHeader("X-CSRFToken", csrfToken);
      }
      xhr.setRequestHeader("X-Requested-With", "XMLHttpRequest");
    },
  });

  window.LeaveUI = {
    setButtonLoading: function ($btn, isLoading, loadingText) {
      const $spinner = $btn.find(".spinner-border");
      const $label = $btn.find(".btn-label");
      if (isLoading) {
        if (!$btn.data("orig-label")) {
          $btn.data("orig-label", $label.text());
        }
        $btn.prop("disabled", true);
        if (loadingText) {
          $label.text(loadingText);
        }
        $spinner.removeClass("d-none");
      } else {
        $btn.prop("disabled", false);
        if ($btn.data("orig-label")) {
          $label.text($btn.data("orig-label"));
        }
        $spinner.addClass("d-none");
      }
    },

    showAlert: function ($container, message, type) {
      $container
        .removeClass("d-none alert-success alert-danger alert-warning alert-info")
        .addClass("alert-" + (type || "info"))
        .text(message);
    },

    showGlobalAlert: function (message, type) {
      const $container = $("#globalAlertContainer");
      const $alert = $("<div>")
        .addClass("alert alert-" + (type || "info") + " alert-dismissible fade show")
        .attr("role", "alert");
      $alert.append($("<span>").text(message));
      $alert.append(
        $("<button>")
          .attr("type", "button")
          .addClass("btn-close")
          .attr("data-bs-dismiss", "alert")
          .attr("aria-label", "Close")
      );
      $container.empty().append($alert);
    },

    extractErrorMessage: function (jqXHR, fallback) {
      if (jqXHR && jqXHR.status === 401) {
        const redirectUrl =
          (jqXHR.responseJSON && jqXHR.responseJSON.redirect) || "/login";
        window.location.href = redirectUrl;
        return "Session expired. Redirecting to login...";
      }
      if (jqXHR && jqXHR.responseJSON && jqXHR.responseJSON.error) {
        return jqXHR.responseJSON.error;
      }
      return fallback || "An unexpected error occurred.";
    },

    statusBadge: function (status) {
      const map = {
        Pending: "bg-warning-subtle text-warning-emphasis border border-warning-subtle",
        Approved: "bg-success-subtle text-success-emphasis border border-success-subtle",
        Rejected: "bg-danger-subtle text-danger-emphasis border border-danger-subtle",
      };
      const cls = map[status] || "bg-secondary-subtle text-secondary";
      return $("<span>")
        .addClass("badge rounded-pill " + cls)
        .text(status || "Unknown");
    },
  };

  $(document).on("click", "#logoutBtn", function () {
    const $btn = $(this);
    $btn.prop("disabled", true);
    $.ajax({
      url: "/auth/logout",
      type: "POST",
      contentType: "application/json",
      data: JSON.stringify({}),
    })
      .done(function (res) {
        window.location.href = (res && res.redirect) || "/login";
      })
      .fail(function () {
        window.location.href = "/logout";
      });
  });
})(jQuery);
