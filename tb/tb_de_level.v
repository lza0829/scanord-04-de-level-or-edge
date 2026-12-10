`timescale 1ns/1ps
`include "timing_params.vh"

// Level listening of the active window: de must stay high for every beat
// inside the window, so the active-beat count equals the window area.
// Outside the window de must never claim a valid pixel, and coordinates
// must be zero-based inside the window / zero outside it.
//
// All checks are phase-independent properties (counts, coordinate coverage,
// bounds), so they do not rely on simulator NBA scheduling order.
module tb_de_level;
    reg clk;
    reg rst_n;
    wire hsync, vsync, de, frame_end, mid_fire;
    wire [`X_W-1:0] pix_x;
    wire [`Y_W-1:0]      pix_y;
    wire [7:0] frame_id;
    wire [3:0] h_back_o, h_front_o, v_back_o, v_front_o;

    localparam integer EXPECT_ACTIVE = `H_ACTIVE_W * `V_ACTIVE_W;

    integer fail;
    integer active_beats;
    integer blank_nonzero;
    integer max_x;
    integer max_y;
    integer x;
    integer y;
    // One coverage slot per window coordinate pair.
    reg seen[0:`H_ACTIVE_W - 1][0:`V_ACTIVE_W - 1];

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
        blank_nonzero = 0;
        max_x = 0;
        max_y = 0;
        for (x = 0; x < `H_ACTIVE_W; x = x + 1)
            for (y = 0; y < `V_ACTIVE_W; y = y + 1)
                seen[x][y] = 1'b0;

        rst_n = 0;
        repeat (4) @(posedge clk);
        rst_n = 1;

        repeat (`H_TOTAL * `V_TOTAL) begin
            @(posedge clk);
            if (de) begin
                active_beats = active_beats + 1;
                // A valid claim must carry in-window zero-based coordinates.
                if ((pix_x >= `H_ACTIVE_W) || (pix_y >= `V_ACTIVE_W)) begin
                    $display("DE_LEVEL_FAIL claim_oob (%0d,%0d)", pix_x, pix_y);
                    fail = 1;
                end else begin
                    if (seen[pix_x][pix_y]) begin
                        $display("DE_LEVEL_FAIL duplicate (%0d,%0d)", pix_x, pix_y);
                        fail = 1;
                    end
                    seen[pix_x][pix_y] = 1'b1;
                end
                if (pix_x > max_x) max_x = pix_x;
                if (pix_y > max_y) max_y = pix_y;
            end else if ((pix_x != 0) || (pix_y != 0)) begin
                // Outside the window coordinates must be forced to zero.
                blank_nonzero = blank_nonzero + 1;
            end
        end

        // Every coordinate pair of the window must be claimed exactly once.
        for (x = 0; x < `H_ACTIVE_W; x = x + 1)
            for (y = 0; y < `V_ACTIVE_W; y = y + 1)
                if (!seen[x][y]) begin
                    $display("DE_LEVEL_FAIL missing (%0d,%0d)", x, y);
                    fail = 1;
                end

        if (active_beats != EXPECT_ACTIVE) begin
            $display("DE_LEVEL_FAIL active_beats=%0d expect=%0d", active_beats, EXPECT_ACTIVE);
            fail = 1;
        end
        if (blank_nonzero != 0) begin
            $display("DE_LEVEL_FAIL blank_nonzero=%0d", blank_nonzero);
            fail = 1;
        end
        if (max_x != (`H_ACTIVE_W - 1) || max_y != (`V_ACTIVE_W - 1)) begin
            $display("DE_LEVEL_FAIL max=(%0d,%0d)", max_x, max_y);
            fail = 1;
        end

        if (fail) begin
            $display("DE_LEVEL_FAIL");
            $finish;
        end
        $display("DE_LEVEL_PASS active_beats=%0d window_area=%0d", active_beats, EXPECT_ACTIVE);
        $finish;
    end
endmodule
