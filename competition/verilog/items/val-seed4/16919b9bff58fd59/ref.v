module cell_385637 (
    input clk,
    input clr_n,
    input go,
    output pulse,
    output end_p
);
  reg [2:0] cnt;
  reg d_q;
  reg t_q;
  reg b_q;
  always @(posedge clk) begin
    if (!clr_n) begin cnt <= 3'd0; d_q <= 1'b0; t_q <= 1'b0; end
    else begin
      d_q <= 1'b0;
      t_q <= go;
      if (go && cnt == 3'd0) cnt <= 3'd4;
      else if (cnt != 3'd0) begin cnt <= cnt - 1'b1; if (cnt == 3'd1) d_q <= 1'b1; end
    end
  end
  assign pulse = (cnt != 3'd0);
  assign end_p = d_q;
endmodule
