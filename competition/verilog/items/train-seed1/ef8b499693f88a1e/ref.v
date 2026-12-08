module engine_e75ae5 (
    input clk,
    input clr,
    input ce,
    output reg [2:0] q,
    output tc
);
  wire last = (q == 3'd5);
  always @(posedge clk) begin
    if (clr) begin q <= 3'd0; end
    else begin
      if (ce) q <= last ? 3'd0 : q + 1'b1;
    end
  end
  assign tc = last;
endmodule
