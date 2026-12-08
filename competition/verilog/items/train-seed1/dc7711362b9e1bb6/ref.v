module logic_af80d0 (
    input clk,
    input clr_n,
    input ce,
    output reg [6:0] value
);
  always @(posedge clk) begin
    if (!clr_n) value <= 7'd1;
    else if (ce) value <= {value[5:0], value[6]} ^ ({7{value[6]}} & 7'b1000000);
  end
endmodule
