module core_3611d2 (
    input clk,
    input clr,
    input ce,
    output reg [1:0] q,
    output tc
);
  reg t;
  wire last = (q == 2'd2);
  always @(posedge clk) begin
    if (clr) begin q <= 2'd0; t <= 1'b0; end
    else begin
      t <= ce && last;
      if (ce) q <= last ? 2'd0 : q + 1'b1;
    end
  end
  assign tc = t;
endmodule
