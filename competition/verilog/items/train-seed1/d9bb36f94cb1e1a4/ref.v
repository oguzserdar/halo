module logic_1c7f0e (
    input clk,
    input srst,
    input step,
    input set,
    input [8:0] init,
    output reg [8:0] out
);
  always @(posedge clk) begin
    if (srst) out <= 9'd230;
    else if (set) out <= init;
    else if (step) out <= {out[0], out[8:1]} ^ ({9{out[0]}} & 9'b000100110);
  end
endmodule
