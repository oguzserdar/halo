module block_b06090 (
    input clk,
    input rst_n,
    input trig,
    output busy
);
  reg [3:0] cnt;
  reg d_q;
  reg t_q;
  reg b_q;
  always @(posedge clk) begin
    if (!rst_n) begin cnt <= 4'd0; d_q <= 1'b0; t_q <= 1'b0; end
    else begin
      d_q <= 1'b0;
      t_q <= trig;
      if (trig) cnt <= 4'd9;
      else if (cnt != 4'd0) begin cnt <= cnt - 1'b1; if (cnt == 4'd1) d_q <= 1'b1; end
    end
  end
  assign busy = (cnt != 4'd0);
endmodule
