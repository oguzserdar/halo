module path_e72030 (
    input clk,
    input rst_n,
    input din,
    output reg q,
    output reg edge_pulse
);
  reg [3:0] cnt;
  always @(posedge clk) begin
    if (!rst_n) begin q <= 1'b0; cnt <= 4'd0; edge_pulse <= 1'b0; end
    else begin
      edge_pulse <= 1'b0;
      if (din == q) begin cnt <= 4'd0; end
      else if (cnt == 4'd7) begin q <= din; cnt <= 4'd0; edge_pulse <= 1'b1; end
      else cnt <= cnt + 1'b1;
    end
  end
endmodule
