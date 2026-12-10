`timescale 1ns/1ps
`include "timing_params.vh"

// Edge listening of the active window: de may be high only on the entry
// beat (first active column) of each active row. Every other in-window
// beat must be inactive, so the active-beat count equals the number of
// active rows and is far smaller than the window area. Outside the window
// de must never claim a valid pixel; coordinates stay zero-based inside
// the window / zero outside it regardless of the marker policy.
//
// Checks are phase-independent properties rather than lockstep geometry,
// so they hold regardless of simulator NBA scheduling order.
module tb_de_edge;
    reg clk;
    reg rst_n;
    wire hsync, vsync, de, frame_end, mid_fire;
    wire [`X_W-1:0] pix_x;
    wire [`Y_W-1:0]      pix_y;
    wire [7:0] frame_id;
    wire [3:0] h_back_o, h_front_o, v_back_o, v_front_o;

    localparam integer WINDOW_AREA = `H_ACTIVE_W * `V_ACTIVE_W;
    localparam integer EXPECT_ACTIVE = `V_ACTIVE_W; // one entry beat per active row
    localparam integer EXPECT_INSIDE_INACTIVE = WINDOW_AREA - `V_ACTIVE_W;

    integer fail;
    integer active_beats;
    integer inactive_with_coords;
    integer y;
    reg row_seen[0:`V_ACTIVE_W - 1];

    scan_core dut (
        .clk       (clk),
        .rst_n     (rst_n),
        .pol_h_low (1'b1),
        .pol_v_low (1'b1),
        .mid_arm   (1'b0),
        .mid_line  (5'd0),
        .porch_load(1'b0),
        .h_back_i  (4'd0),
        .h_front_i (4'd0),
        .v_back_i  (4'd0),
        .v_front_i (4'd0),
        .hsync     (hsync),
        .vsync     (vsync),
        .de        (de),
        .pix_x     (pix_x),
        .pix_y     (pix_y),
        .frame_end (frame_end),
        .frame_id  (frame_id),
        .mid_fire  (mid_fire),
        .h_back_o  (h_back_o),
        .h_front_o (h_front_o),
        .v_back_o  (v_back_o),
        .v_front_o (v_front_o)
    );

    initial begin
        clk = 0;
        forever #5 clk = ~clk;
    end

    initial begin
        fail = 0;
        active_beats = 0;
        inactive_with_coords = 0;
        for (y = 0; y < `V_ACTIVE_W; y = y + 1)
            row_seen[y] = 1'b0;

        rst_n = 0;
        repeat (4) @(posedge clk);
        rst_n = 1;

        repeat (`H_TOTAL * `V_TOTAL) begin
            @(posedge clk);
            if (de) begin
                active_beats = active_beats + 1;
                // Entry beat must sit on the first active column.
                if (pix_x != 0) begin
                    $display("DE_EDGE_FAIL non_entry_col x=%0d y=%0d", pix_x, pix_y);
                    fail = 1;
                end
                if (pix_y >= `V_ACTIVE_W) begin
                    $display("DE_EDGE_FAIL row_oob y=%0d", pix_y);
                    fail = 1;
                end else begin
                    if (row_seen[pix_y]) begin
                        // A repeated (0,row) can only be a blanking false
                        // claim or a duplicated entry; both are illegal.
                        $display("DE_EDGE_FAIL duplicate/blank_claim y=%0d", pix_y);
                        fail = 1;
                    end
                    row_seen[pix_y] = 1'b1;
                end
            end else if ((pix_x != 0) || (pix_y != 0)) begin
                // In-window but marker inactive (blanking beats carry 0,0
                // and are correctly excluded from this count).
                inactive_with_coords = inactive_with_coords + 1;
            end
        end

        for (y = 0; y < `V_ACTIVE_W; y = y + 1)
            if (!row_seen[y]) begin
                $display("DE_EDGE_FAIL missing_entry row=%0d", y);
                fail = 1;
            end

        if (active_beats != EXPECT_ACTIVE) begin
            $display("DE_EDGE_FAIL active_beats=%0d expect=%0d", active_beats, EXPECT_ACTIVE);
            fail = 1;
        end
        if (!(active_beats < WINDOW_AREA)) begin
            $display("DE_EDGE_FAIL edge count %0d not below area %0d", active_beats, WINDOW_AREA);
            fail = 1;
        end
        if (inactive_with_coords != EXPECT_INSIDE_INACTIVE) begin
            $display("DE_EDGE_FAIL inside_inactive=%0d expect=%0d",
                     inactive_with_coords, EXPECT_INSIDE_INACTIVE);
            fail = 1;
        end

        if (fail) begin
            $display("DE_EDGE_FAIL");
            $finish;
        end
        $display("DE_EDGE_PASS active_beats=%0d entries=%0d window_area=%0d",
                 active_beats, EXPECT_ACTIVE, WINDOW_AREA);
        $finish;
    end
endmodule
