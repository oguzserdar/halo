module path_7db362 (
    input clk,
    input clr,
    input ce,
    output reg [3:0] q,
    output tc
);
  wire last = (q == 4'd0);
  always @(posedge clk) begin
    if (clr) begin q <= 4'd8; end
    else begin
      if (ce) q <= last ? 4'd8 : q - 1'b1;
    end
  end
  assign tc = last;
endmodule
