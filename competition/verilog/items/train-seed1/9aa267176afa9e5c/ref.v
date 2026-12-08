module cell_78b276 (
    input clk,
    input clr,
    input ce,
    output reg [5:0] value
);
  always @(posedge clk) begin
    if (clr) value <= 6'd51;
    else if (ce) value <= {value[4:0], value[5]} ^ ({6{value[5]}} & 6'b010010);
  end
endmodule
