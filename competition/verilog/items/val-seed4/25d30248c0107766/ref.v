module logic_296446 (
    input clk,
    input clr,
    input go,
    output pulse,
    output end_p
);
  reg [1:0] cnt;
  reg d_q;
  reg t_q;
  reg b_q;
  always @(posedge clk) begin
    if (clr) begin cnt <= 2'd0; d_q <= 1'b0; t_q <= 1'b0; end
    else begin
      d_q <= 1'b0;
      t_q <= go;
      if (go) cnt <= 2'd2;
      else if (cnt != 2'd0) begin cnt <= cnt - 1'b1; if (cnt == 2'd1) d_q <= 1'b1; end
    end
  end
  assign pulse = (cnt != 2'd0);
  assign end_p = d_q;
endmodule
