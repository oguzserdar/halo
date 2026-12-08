module block_2f1ef5 (
    input clk,
    input clr_n,
    input ce,
    output reg [9:0] value
);
  always @(posedge clk) begin
    if (!clr_n) value <= 10'd546;
    else if (ce) value <= {value[8:0], value[9]} ^ ({10{value[9]}} & 10'b0000110010);
  end
endmodule
