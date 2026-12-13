/* Employee Dashboard AJAX interactions */

(function ($) {
  "use strict";

  $(function () {
    let leaveItemsById = {};
    let cancelTargetId = null;
    let isSubmitting = false;

    const leaveModalEl = document.getElementById("leaveFormModal");
    const leaveModal = new bootstrap.Modal(leaveModalEl);
    const cancelModalEl = document.getElementById("cancelConfirmModal");
    const cancelModal = new bootstrap.Modal(cancelModalEl);

    function loadSummary() {
      $.ajax({
        url: "/api/client/leaves/summary",
        type: "GET",
      })
        .done(function (res) {
          const s = (res && res.summary) || {};
          $("#summaryTotal").text(s.total ?? 0);
          $("#summaryPending").text(s.pending ?? 0);
          $("#summaryApproved").text(s.approved ?? 0);
          $("#summaryRejected").text(s.rejected ?? 0);
        })
        .fail(function (jqXHR) {
          window.LeaveUI.extractErrorMessage(jqXHR);
        });
    }

    function renderLeaves(leaves) {
      const $tbody = $("#employeeLeavesBody");
      const $empty = $("#employeeEmptyState");
      $tbody.empty();
      leaveItemsById = {};

      if (!leaves || leaves.length === 0) {
        $empty.removeClass("d-none");
        return;
      }

      $empty.addClass("d-none");
      leaves.forEach(function (item) {
        leaveItemsById[item.id] = item;
        const $tr = $("<tr>");

        $tr.append($("<td>").addClass("fw-semibold").text("#" + item.id));
        $tr.append($("<td>").text(item.leave_type));
        $tr.append($("<td>").text(item.start_date));
        $tr.append($("<td>").text(item.end_date));
        $tr.append($("<td>").addClass("reason-cell").text(item.reason));
        $tr.append($("<td>").append(window.LeaveUI.statusBadge(item.status)));
        $tr.append(
          $("<td>")
            .addClass("reason-cell text-muted small")
            .text(item.admin_comment ? item.admin_comment : "—")
        );

        const $actions = $("<td>").addClass("text-end text-nowrap");
        if (item.status === "Pending") {
          const $editBtn = $("<button>")
            .attr("type", "button")
            .addClass("btn btn-outline-primary btn-sm me-1 js-edit-leave")
            .data("id", item.id)
            .text("Edit");
          const $cancelBtn = $("<button>")
            .attr("type", "button")
            .addClass("btn btn-outline-danger btn-sm js-cancel-leave")
            .data("id", item.id)
            .text("Cancel");
          $actions.append($editBtn).append($cancelBtn);
        } else {
          $actions.append($("<span>").addClass("text-muted small").text("Locked"));
        }
        $tr.append($actions);
        $tbody.append($tr);
      });
    }

    function loadLeaves() {
      const status = $("#employeeStatusFilter").val();
      const query = status ? { status: status } : {};

      $("#leavesLoading").removeClass("d-none");
      $.ajax({
        url: "/api/client/leaves",
        type: "GET",
        data: query,
      })
        .done(function (res) {
          renderLeaves((res && res.leaves) || []);
        })
        .fail(function (jqXHR) {
          const msg = window.LeaveUI.extractErrorMessage(
            jqXHR,
            "Failed to load leave requests."
          );
          window.LeaveUI.showGlobalAlert(msg, "danger");
        })
        .always(function () {
          $("#leavesLoading").addClass("d-none");
        });
    }

    function refreshDashboard() {
      loadSummary();
      loadLeaves();
    }

    $("#openCreateModalBtn").on("click", function () {
      $("#leaveModalTitle").text("New Leave Request");
      $("#editLeaveId").val("");
      $("#leaveType").val("");
      $("#startDate").val("");
      $("#endDate").val("");
      $("#reason").val("");
      $("#leaveFormAlert").addClass("d-none");
      $("#saveLeaveBtn .btn-label").text("Submit Request");
    });

    $(document).on("click", ".js-edit-leave", function () {
      const id = $(this).data("id");
      const item = leaveItemsById[id];
      if (!item) {
        return;
      }
      $("#leaveModalTitle").text("Edit Leave Request #" + id);
      $("#editLeaveId").val(id);
      $("#leaveType").val(item.leave_type);
      $("#startDate").val(item.start_date);
      $("#endDate").val(item.end_date);
      $("#reason").val(item.reason);
      $("#leaveFormAlert").addClass("d-none");
      $("#saveLeaveBtn .btn-label").text("Save Changes");
      leaveModal.show();
    });

    $("#leaveRequestForm").on("submit", function (e) {
      e.preventDefault();
      if (isSubmitting) {
        return;
      }

      const editId = $("#editLeaveId").val();
      const payload = {
        leave_type: $("#leaveType").val(),
        start_date: $("#startDate").val(),
        end_date: $("#endDate").val(),
        reason: ($("#reason").val() || "").trim(),
      };

      const $formAlert = $("#leaveFormAlert");
      if (!payload.leave_type || !payload.start_date || !payload.end_date || !payload.reason) {
        window.LeaveUI.showAlert($formAlert, "All fields are required.", "danger");
        return;
      }
      if (payload.end_date < payload.start_date) {
        window.LeaveUI.showAlert(
          $formAlert,
          "End date must not precede start date.",
          "danger"
        );
        return;
      }

      isSubmitting = true;
      const $btn = $("#saveLeaveBtn");
      $formAlert.addClass("d-none");
      window.LeaveUI.setButtonLoading($btn, true, editId ? "Saving..." : "Submitting...");

      $.ajax({
        url: editId ? "/api/client/leaves/" + editId : "/api/client/leaves",
        type: editId ? "PATCH" : "POST",
        contentType: "application/json",
        data: JSON.stringify(payload),
      })
        .done(function (res) {
          leaveModal.hide();
          window.LeaveUI.showGlobalAlert(
            (res && res.message) || "Leave request saved.",
            "success"
          );
          refreshDashboard();
        })
        .fail(function (jqXHR) {
          const msg = window.LeaveUI.extractErrorMessage(
            jqXHR,
            "Unable to save leave request."
          );
          window.LeaveUI.showAlert($formAlert, msg, "danger");
        })
        .always(function () {
          isSubmitting = false;
          window.LeaveUI.setButtonLoading($btn, false);
        });
    });

    $(document).on("click", ".js-cancel-leave", function () {
      cancelTargetId = $(this).data("id");
      $("#cancelLeaveLabel").text("#" + cancelTargetId);
      cancelModal.show();
    });

    $("#confirmCancelBtn").on("click", function () {
      if (!cancelTargetId || isSubmitting) {
        return;
      }
      isSubmitting = true;
      const $btn = $(this);
      window.LeaveUI.setButtonLoading($btn, true, "Cancelling...");

      $.ajax({
        url: "/api/client/leaves/" + cancelTargetId,
        type: "DELETE",
      })
        .done(function (res) {
          cancelModal.hide();
          window.LeaveUI.showGlobalAlert(
            (res && res.message) || "Leave request cancelled.",
            "success"
          );
          refreshDashboard();
        })
        .fail(function (jqXHR) {
          cancelModal.hide();
          const msg = window.LeaveUI.extractErrorMessage(
            jqXHR,
            "Unable to cancel leave request."
          );
          window.LeaveUI.showGlobalAlert(msg, "danger");
        })
        .always(function () {
          cancelTargetId = null;
          isSubmitting = false;
          window.LeaveUI.setButtonLoading($btn, false);
        });
    });

    $("#employeeStatusFilter").on("change", loadLeaves);
    $("#refreshEmployeeLeavesBtn").on("click", refreshDashboard);

    refreshDashboard();
  });
})(jQuery);
