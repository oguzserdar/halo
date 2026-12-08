module unit_abf7f8 (
    input clk,
    input clr,
    input ce,
    output reg [4:0] value
);
  always @(posedge clk) begin
    if (clr) value <= 5'd26;
    else if (ce) value <= {value[3:0], value[4]} ^ ({5{value[4]}} & 5'b01000);
  end
endmodule
