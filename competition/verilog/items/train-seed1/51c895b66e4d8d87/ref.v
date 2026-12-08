module path_12a48e (
    input clk,
    input clr_n,
    input ce,
    output reg [4:0] value
);
  always @(posedge clk) begin
    if (!clr_n) value <= 5'd30;
    else if (ce) value <= {value[0], value[4:1]} ^ ({5{value[0]}} & 5'b00010);
  end
endmodule
