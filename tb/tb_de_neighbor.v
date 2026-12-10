`timescale 1ns/1ps
`include "timing_params.vh"

// Neighbor isolation for the DE ledger: two cores run side by side under the
// same marker policy. Each core keeps its own active-beat ledger; the two
// ledgers must never get crossed. Both must obey the same listening and must
// never claim a valid beat outside the window. Checks are phase-independent
// aggregate properties.
module tb_de_neighbor;
    reg clk = 0;
    always #5 clk = ~clk;

    reg rst_n = 0;

    wire hsync_a, vsync_a, de_a, frame_end_a, mid_fire_a;
    wire hsync_b, vsync_b, de_b, frame_end_b, mid_fire_b;
    wire [`X_W-1:0] x_a, y_a, x_b, y_b;
    wire [7:0] fid_a, fid_b;
    wire [3:0] hbo_a, hfo_a, vbo_a, vfo_a;
    wire [3:0] hbo_b, hfo_b, vbo_b, vfo_b;

`ifdef DE_MODE_EDGE
    localparam integer EXPECT = `V_ACTIVE_W;
`else
    localparam integer EXPECT = `H_ACTIVE_W * `V_ACTIVE_W;
`endif

    integer beats_a;
    integer beats_b;
    integer bad_claim_a;   // valid marker with out-of-window coordinates
    integer bad_claim_b;
    integer mismatch;      // beats where only one neighbor marks valid
    integer fail;

    scan_core core_a (
        .clk(clk), .rst_n(rst_n),
        .pol_h_low(1'b1), .pol_v_low(1'b1),
        .mid_arm(1'b0), .mid_line(5'd0),
        .porch_load(1'b0),
        .h_back_i(4'd0), .h_front_i(4'd0), .v_back_i(4'd0), .v_front_i(4'd0),
        .hsync(hsync_a), .vsync(vsync_a), .de(de_a),
        .pix_x(x_a), .pix_y(y_a),
        .frame_end(frame_end_a), .frame_id(fid_a), .mid_fire(mid_fire_a),
        .h_back_o(hbo_a), .h_front_o(hfo_a), .v_back_o(vbo_a), .v_front_o(vfo_a)
    );

    scan_core core_b (
        .clk(clk), .rst_n(rst_n),
        .pol_h_low(1'b1), .pol_v_low(1'b1),
        .mid_arm(1'b0), .mid_line(5'd0),
        .porch_load(1'b0),
        .h_back_i(4'd0), .h_front_i(4'd0), .v_back_i(4'd0), .v_front_i(4'd0),
        .hsync(hsync_b), .vsync(vsync_b), .de(de_b),
        .pix_x(x_b), .pix_y(y_b),
        .frame_end(frame_end_b), .frame_id(fid_b), .mid_fire(mid_fire_b),
        .h_back_o(hbo_b), .h_front_o(hfo_b), .v_back_o(vbo_b), .v_front_o(vfo_b)
    );

    initial begin
        beats_a = 0;
        beats_b = 0;
        bad_claim_a = 0;
        bad_claim_b = 0;
        mismatch = 0;
        fail = 0;
        rst_n = 0;
        repeat (4) @(posedge clk);
        rst_n = 1;

        repeat (`H_TOTAL * `V_TOTAL) begin
            @(posedge clk);
`ifdef DE_MODE_EDGE
            if (de_a) begin
                beats_a = beats_a + 1;
                if (x_a != 0 || y_a >= `V_ACTIVE_W) bad_claim_a = bad_claim_a + 1;
            end
            if (de_b) begin
                beats_b = beats_b + 1;
                if (x_b != 0 || y_b >= `V_ACTIVE_W) bad_claim_b = bad_claim_b + 1;
            end
`else
            if (de_a) begin
                beats_a = beats_a + 1;
                if (x_a >= `H_ACTIVE_W || y_a >= `V_ACTIVE_W) bad_claim_a = bad_claim_a + 1;
            end
            if (de_b) begin
                beats_b = beats_b + 1;
                if (x_b >= `H_ACTIVE_W || y_b >= `V_ACTIVE_W) bad_claim_b = bad_claim_b + 1;
            end
`endif
            if (de_a != de_b)
                mismatch = mismatch + 1;
        end

        if (beats_a != EXPECT || beats_b != EXPECT) begin
            $display("DE_NEIGHBOR_FAIL beats_a=%0d beats_b=%0d expect=%0d",
                     beats_a, beats_b, EXPECT);
            fail = 1;
        end
        if (bad_claim_a != 0 || bad_claim_b != 0) begin
            $display("DE_NEIGHBOR_FAIL outside_claims a=%0d b=%0d", bad_claim_a, bad_claim_b);
            fail = 1;
        end
        if (mismatch != 0) begin
            $display("DE_NEIGHBOR_FAIL ledger_mismatch=%0d", mismatch);
            fail = 1;
        end

        if (fail) begin
            $display("DE_NEIGHBOR_FAIL");
            $finish;
        end
        $display("DE_NEIGHBOR_PASS beats_a=%0d beats_b=%0d", beats_a, beats_b);
        $finish;
    end
endmodule
