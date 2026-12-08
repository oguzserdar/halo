module engine_aa7c56 (
    input clk,
    input rst,
    input trig,
    output busy
);
  reg [2:0] cnt;
  reg d_q;
  reg t_q;
  reg b_q;
  always @(posedge clk) begin
    if (rst) begin cnt <= 3'd0; d_q <= 1'b0; t_q <= 1'b0; end
    else begin
      d_q <= 1'b0;
      t_q <= trig;
      if (trig && cnt == 3'd0) cnt <= 3'd5;
      else if (cnt != 3'd0) begin cnt <= cnt - 1'b1; if (cnt == 3'd1) d_q <= 1'b1; end
    end
  end
  assign busy = (cnt != 3'd0);
endmodule
