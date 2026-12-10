`include "timing_params.vh"

// Active pixel window + zero-based coordinates inside the window.
//
// DE marker policy (two listenings of the same window):
//   level listening (default): de is high for every beat inside the window,
//                              so the active-beat count equals the window area;
//   edge listening (`DE_MODE_EDGE): de is high only on the entry beat of each
//                              window row (the first active beat of the line),
//                              every other in-window beat is inactive, so the
//                              active-beat count equals the number of active
//                              rows and is far smaller than the window area.
// Both policies keep de low outside the window: the blanking region must never
// claim a valid pixel. The logic is purely combinational, so no latch can be
// inferred from this fork.
module active_window (
    input  wire [`X_W:0]        h_count,
    input  wire [`Y_W:0]        v_count,
    output wire                 de,
    output wire [`X_W-1:0]      pix_x,
    output wire [`Y_W-1:0]      pix_y
);
    wire h_active;
    wire v_active;
    localparam integer H0 = `H_SYNC_W + `H_BACK_W;
    localparam integer V0 = `V_SYNC_W + `V_BACK_W;

    assign h_active = (h_count >= H0) && (h_count < (H0 + `H_ACTIVE_W));
    assign v_active = (v_count >= V0) && (v_count < (V0 + `V_ACTIVE_W));

`ifdef DE_MODE_EDGE
    // Edge listening: only the entry beat (first active column of an active
    // row) carries the valid marker. Outside the window de stays low.
    wire de_entry = h_active && v_active && (h_count == H0);
    assign de = de_entry;
`else
    // Level listening: the marker stays asserted for the whole window.
    assign de = h_active & v_active;
`endif

    // Coordinates belong to the window itself, independent of the marker
    // policy: zero-based inside the window, forced to zero outside it.
    wire in_window = h_active & v_active;
    assign pix_x = in_window ? (h_count - H0) : {`X_W{1'b0}};
    assign pix_y = in_window ? (v_count - V0) : {`Y_W{1'b0}};
endmodule
