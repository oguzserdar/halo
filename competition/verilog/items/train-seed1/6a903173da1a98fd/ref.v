module block_d204df (
    input clk,
    input clr_n,
    input ce,
    output reg [3:0] value
);
  always @(posedge clk) begin
    if (!clr_n) value <= 4'd2;
    else if (ce) value <= {value[2:0], value[3]} ^ ({4{value[3]}} & 4'b0100);
  end
endmodule
