module path_2ecc81 (
    input clk,
    input clr,
    input ce,
    output reg [6:0] value
);
  always @(posedge clk) begin
    if (clr) value <= 7'd88;
    else if (ce) value <= {value[5:0], value[6]} ^ ({7{value[6]}} & 7'b0011100);
  end
endmodule
