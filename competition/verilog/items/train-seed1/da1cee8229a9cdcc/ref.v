module engine_e02194 (
    input clk,
    input clr_n,
    input ce,
    output reg [1:0] q,
    output tc
);
  wire last = (q == 2'd0);
  always @(posedge clk) begin
    if (!clr_n) begin q <= 2'd2; end
    else begin
      if (ce) q <= last ? 2'd2 : q - 1'b1;
    end
  end
  assign tc = last;
endmodule
