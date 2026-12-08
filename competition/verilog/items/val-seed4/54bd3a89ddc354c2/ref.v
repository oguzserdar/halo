module block_41f76c (
    input clk,
    input rst_n,
    input a,
    output q
);
  reg [3:0] cnt;
  reg d_q;
  reg t_q;
  reg b_q;
  always @(posedge clk) begin
    if (!rst_n) begin cnt <= 4'd0; d_q <= 1'b0; t_q <= 1'b0; end
    else begin
      d_q <= 1'b0;
      t_q <= a;
      if (a && cnt == 4'd0) cnt <= 4'd12;
      else if (cnt != 4'd0) begin cnt <= cnt - 1'b1; if (cnt == 4'd1) d_q <= 1'b1; end
    end
  end
  assign q = (cnt != 4'd0);
endmodule
