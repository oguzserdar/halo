module logic_80fc88 (
    input clk,
    input clr_n,
    input go,
    output pulse
);
  reg [3:0] cnt;
  reg d_q;
  reg t_q;
  reg b_q;
  always @(posedge clk) begin
    if (!clr_n) begin cnt <= 4'd0; d_q <= 1'b0; t_q <= 1'b0; end
    else begin
      d_q <= 1'b0;
      t_q <= go;
      if (go && cnt == 4'd0) cnt <= 4'd8;
      else if (cnt != 4'd0) begin cnt <= cnt - 1'b1; if (cnt == 4'd1) d_q <= 1'b1; end
    end
  end
  assign pulse = (cnt != 4'd0);
endmodule
