module block_a33074 (
    input clk,
    input rst_n,
    input din,
    output reg q,
    output reg edge_pulse
);
  reg [2:0] cnt;
  always @(posedge clk) begin
    if (!rst_n) begin q <= 1'b1; cnt <= 3'd0; edge_pulse <= 1'b0; end
    else begin
      edge_pulse <= 1'b0;
      if (din == q) begin cnt <= 3'd0; end
      else if (cnt == 3'd3) begin q <= din; cnt <= 3'd0; edge_pulse <= 1'b1; end
      else cnt <= cnt + 1'b1;
    end
  end
endmodule
