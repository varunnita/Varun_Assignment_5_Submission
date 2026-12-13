/* Administrator Dashboard AJAX interactions */

(function ($) {
  "use strict";

  $(function () {
    let requestsById = {};
    let isSubmitting = false;

    const decisionModalEl = document.getElementById("decisionModal");
    const decisionModal = new bootstrap.Modal(decisionModalEl);

    function loadEmployees() {
      $.ajax({
        url: "/api/client/employees",
        type: "GET",
      })
        .done(function (res) {
          const employees = (res && res.employees) || [];
          const $select = $("#filterEmployee");
          const currentVal = $select.val();
          $select.find("option:not(:first)").remove();
          employees.forEach(function (emp) {
            if (emp.role === "Employee") {
              $select.append(
                $("<option>")
                  .val(emp.id)
                  .text(emp.full_name + " (" + emp.email + ")")
              );
            }
          });
          if (currentVal) {
            $select.val(currentVal);
          }
        })
        .fail(function (jqXHR) {
          window.LeaveUI.extractErrorMessage(jqXHR);
        });
    }

    function loadSummary() {
      $.ajax({
        url: "/api/client/leaves/summary",
        type: "GET",
      })
        .done(function (res) {
          const s = (res && res.summary) || {};
          $("#adminSummaryTotal").text(s.total ?? 0);
          $("#adminSummaryPending").text(s.pending ?? 0);
          $("#adminSummaryApproved").text(s.approved ?? 0);
          $("#adminSummaryRejected").text(s.rejected ?? 0);
        })
        .fail(function (jqXHR) {
          window.LeaveUI.extractErrorMessage(jqXHR);
        });
    }

    function renderAdminTable(leaves) {
      const $tbody = $("#adminLeavesBody");
      const $empty = $("#adminEmptyState");
      $tbody.empty();
      requestsById = {};

      if (!leaves || leaves.length === 0) {
        $empty.removeClass("d-none");
        return;
      }

      $empty.addClass("d-none");
      leaves.forEach(function (item) {
        requestsById[item.id] = item;
        const $tr = $("<tr>");

        $tr.append($("<td>").addClass("fw-semibold").text("#" + item.id));

        const $empBtn = $("<button>")
          .attr("type", "button")
          .addClass("btn btn-link btn-sm p-0 text-decoration-none fw-medium js-emp-history")
          .data("employee-id", item.employee_id)
          .attr("title", "View this employee's leave history")
          .text(item.employee_name || "Employee #" + item.employee_id);
        const $empCell = $("<td>")
          .append($empBtn)
          .append($("<div>").addClass("small text-muted").text(item.employee_email || ""));
        $tr.append($empCell);

        $tr.append($("<td>").text(item.leave_type));
        $tr.append($("<td>").text(item.start_date + " to " + item.end_date));
        $tr.append($("<td>").addClass("reason-cell").text(item.reason));
        $tr.append($("<td>").append(window.LeaveUI.statusBadge(item.status)));
        $tr.append(
          $("<td>")
            .addClass("reason-cell text-muted small")
            .text(item.admin_comment ? item.admin_comment : "—")
        );

        const $actions = $("<td>").addClass("text-end text-nowrap");
        if (item.status === "Pending") {
          const $approveBtn = $("<button>")
            .attr("type", "button")
            .addClass("btn btn-success btn-sm me-1 js-decide-leave")
            .data("id", item.id)
            .data("decision", "Approved")
            .text("Approve");
          const $rejectBtn = $("<button>")
            .attr("type", "button")
            .addClass("btn btn-danger btn-sm js-decide-leave")
            .data("id", item.id)
            .data("decision", "Rejected")
            .text("Reject");
          $actions.append($approveBtn).append($rejectBtn);
        } else {
          $actions.append($("<span>").addClass("text-muted small").text("Decided"));
        }
        $tr.append($actions);
        $tbody.append($tr);
      });
    }

    function loadAdminLeaves() {
      const params = {};
      const status = $("#filterStatus").val();
      const employeeId = $("#filterEmployee").val();
      const startDate = $("#filterStartDate").val();
      const endDate = $("#filterEndDate").val();

      if (status) params.status = status;
      if (employeeId) params.employee_id = employeeId;
      if (startDate) params.start_date = startDate;
      if (endDate) params.end_date = endDate;

      if (employeeId) {
        const selectedName = $("#filterEmployee option:selected").text();
        $("#adminTableHeading").text("Leave History: " + selectedName);
      } else {
        $("#adminTableHeading").text("All Leave Requests");
      }

      $("#adminLeavesLoading").removeClass("d-none");
      $.ajax({
        url: "/api/client/leaves",
        type: "GET",
        data: params,
      })
        .done(function (res, _textStatus, jqXHR) {
          const cacheHeader = jqXHR.getResponseHeader("X-Cache") || "NONE";
          $("#adminCacheIndicator").text("Cache: " + cacheHeader);
          renderAdminTable((res && res.leaves) || []);
        })
        .fail(function (jqXHR) {
          const msg = window.LeaveUI.extractErrorMessage(
            jqXHR,
            "Failed to load organization leave requests."
          );
          window.LeaveUI.showGlobalAlert(msg, "danger");
        })
        .always(function () {
          $("#adminLeavesLoading").addClass("d-none");
        });
    }

    function refreshAdminDashboard() {
      loadSummary();
      loadAdminLeaves();
    }

    $("#adminFilterForm").on("submit", function (e) {
      e.preventDefault();
      loadAdminLeaves();
    });

    $("#resetFiltersBtn").on("click", function () {
      $("#filterStatus").val("");
      $("#filterEmployee").val("");
      $("#filterStartDate").val("");
      $("#filterEndDate").val("");
      loadAdminLeaves();
    });

    $(document).on("click", ".js-emp-history", function () {
      const empId = $(this).data("employee-id");
      $("#filterEmployee").val(String(empId));
      loadAdminLeaves();
    });

    $(document).on("click", ".js-decide-leave", function () {
      const id = $(this).data("id");
      const decision = $(this).data("decision");
      const item = requestsById[id];
      if (!item) {
        return;
      }

      $("#decisionLeaveId").val(id);
      $("#decisionStatusValue").val(decision);
      $("#decisionEmployeeName").text(item.employee_name || "Employee #" + item.employee_id);
      $("#decisionLeaveType").text(item.leave_type);
      $("#decisionDates").text(item.start_date + " to " + item.end_date);
      $("#decisionReason").text(item.reason);
      $("#adminComment").val("");
      $("#decisionAlert").addClass("d-none");

      const $confirmBtn = $("#confirmDecisionBtn");
      $confirmBtn.removeClass("btn-success btn-danger btn-primary");
      if (decision === "Approved") {
        $("#decisionModalTitle").text("Approve Leave Request #" + id);
        $confirmBtn.addClass("btn-success").find(".btn-label").text("Confirm Approval");
      } else {
        $("#decisionModalTitle").text("Reject Leave Request #" + id);
        $confirmBtn.addClass("btn-danger").find(".btn-label").text("Confirm Rejection");
      }
      decisionModal.show();
    });

    $("#decisionForm").on("submit", function (e) {
      e.preventDefault();
      if (isSubmitting) {
        return;
      }

      const id = $("#decisionLeaveId").val();
      const status = $("#decisionStatusValue").val();
      const comment = ($("#adminComment").val() || "").trim();

      isSubmitting = true;
      const $btn = $("#confirmDecisionBtn");
      $("#decisionAlert").addClass("d-none");
      window.LeaveUI.setButtonLoading($btn, true, "Saving...");

      $.ajax({
        url: "/api/client/leaves/" + id + "/decision",
        type: "PATCH",
        contentType: "application/json",
        data: JSON.stringify({
          status: status,
          admin_comment: comment || null,
        }),
      })
        .done(function (res) {
          decisionModal.hide();
          window.LeaveUI.showGlobalAlert(
            (res && res.message) || "Decision recorded.",
            "success"
          );
          refreshAdminDashboard();
        })
        .fail(function (jqXHR) {
          const msg = window.LeaveUI.extractErrorMessage(
            jqXHR,
            "Unable to record decision."
          );
          window.LeaveUI.showAlert($("#decisionAlert"), msg, "danger");
        })
        .always(function () {
          isSubmitting = false;
          window.LeaveUI.setButtonLoading($btn, false);
        });
    });

    $("#refreshAdminBtn").on("click", refreshAdminDashboard);

    loadEmployees();
    refreshAdminDashboard();
  });
})(jQuery);
