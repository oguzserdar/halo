module unit_243764 (
    input clk,
    input clr,
    input ce,
    input wr,
    input [5:0] d,
    output reg [5:0] value
);
  always @(posedge clk) begin
    if (clr) value <= 6'd46;
    else if (wr) value <= d;
    else if (ce) value <= {value[0], value[5:1]} ^ ({6{value[0]}} & 6'b000010);
  end
endmodule
