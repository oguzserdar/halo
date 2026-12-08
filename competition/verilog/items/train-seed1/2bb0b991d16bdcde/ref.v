module logic_605a58 (
    input clk,
    input clr,
    input ce,
    input wr,
    input [4:0] d,
    output reg [4:0] value
);
  always @(posedge clk) begin
    if (clr) value <= 5'd22;
    else if (wr) value <= d;
    else if (ce) value <= {value[0], value[4:1]} ^ ({5{value[0]}} & 5'b00100);
  end
endmodule
