module unit_9638ee (
    input clk,
    input clr,
    input ce,
    output reg [9:0] value
);
  always @(posedge clk) begin
    if (clr) value <= 10'd619;
    else if (ce) value <= {value[8:0], value[9]} ^ ({10{value[9]}} & 10'b1000000110);
  end
endmodule
