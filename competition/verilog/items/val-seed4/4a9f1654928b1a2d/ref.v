module path_3ad2a3 (
    input clk,
    input reset,
    input start,
    output active,
    output fin
);
  reg [2:0] cnt;
  reg d_q;
  reg t_q;
  reg b_q;
  always @(posedge clk) begin
    if (reset) begin cnt <= 3'd0; d_q <= 1'b0; t_q <= 1'b0; end
    else begin
      d_q <= 1'b0;
      t_q <= start;
      if (start && cnt == 3'd0) cnt <= 3'd6;
      else if (cnt != 3'd0) begin cnt <= cnt - 1'b1; if (cnt == 3'd1) d_q <= 1'b1; end
    end
  end
  assign active = (cnt != 3'd0);
  assign fin = d_q;
endmodule
