module cell_5d9b71 (
    input clk,
    input clr,
    input ce,
    output reg [1:0] q,
    output tc
);
  wire last = (q == 2'd2);
  always @(posedge clk) begin
    if (clr) begin q <= 2'd0; end
    else begin
      if (ce) q <= last ? 2'd0 : q + 1'b1;
    end
  end
  assign tc = last;
endmodule
