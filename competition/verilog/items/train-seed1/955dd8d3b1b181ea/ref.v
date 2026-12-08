module logic_6276c0 (
    input clk,
    input clr_n,
    input ce,
    output reg [4:0] value
);
  always @(posedge clk) begin
    if (!clr_n) value <= 5'd27;
    else if (ce) value <= {value[3:0], value[4]} ^ ({5{value[4]}} & 5'b01110);
  end
endmodule
