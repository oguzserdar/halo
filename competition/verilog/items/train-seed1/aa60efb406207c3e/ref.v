module block_12d923 (
    input clk,
    input clr,
    input ce,
    output reg [3:0] q,
    output tc
);
  reg t;
  wire last = (q == 4'd0);
  always @(posedge clk) begin
    if (clr) begin q <= 4'd10; t <= 1'b0; end
    else begin
      t <= ce && last;
      if (ce) q <= last ? 4'd10 : q - 1'b1;
    end
  end
  assign tc = t;
endmodule
