module stage_388f09 (
    input clk,
    input clr_n,
    input ce,
    output reg [2:0] q,
    output tc
);
  reg t;
  wire last = (q == 3'd5);
  always @(posedge clk) begin
    if (!clr_n) begin q <= 3'd0; t <= 1'b0; end
    else begin
      t <= ce && last;
      if (ce) q <= last ? 3'd0 : q + 1'b1;
    end
  end
  assign tc = t;
endmodule
