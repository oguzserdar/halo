module stage_be2104 (
    input clk,
    input clr_n,
    input ce,
    output reg [3:0] q,
    output tc
);
  reg t;
  wire last = (q == 4'd0);
  always @(posedge clk) begin
    if (!clr_n) begin q <= 4'd8; t <= 1'b0; end
    else begin
      t <= ce && last;
      if (ce) q <= last ? 4'd8 : q - 1'b1;
    end
  end
  assign tc = t;
endmodule
