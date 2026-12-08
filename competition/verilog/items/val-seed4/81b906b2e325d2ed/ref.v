module logic_f0ef80 (
    input clk,
    input rst,
    input a,
    output q,
    output z
);
  reg [3:0] cnt;
  reg d_q;
  reg t_q;
  reg b_q;
  always @(posedge clk) begin
    if (rst) begin cnt <= 4'd0; d_q <= 1'b0; t_q <= 1'b0; end
    else begin
      d_q <= 1'b0;
      t_q <= a;
      if (a && cnt == 4'd0) cnt <= 4'd10;
      else if (cnt != 4'd0) begin cnt <= cnt - 1'b1; if (cnt == 4'd1) d_q <= 1'b1; end
    end
  end
  assign q = (cnt != 4'd0);
  assign z = d_q;
endmodule
