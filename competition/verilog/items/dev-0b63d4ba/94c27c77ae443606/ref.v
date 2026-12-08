module logic_379621 (
    input clk,
    input reset_n,
    input ctl,
    output flags
);
  reg [1:0] st;
  reg [0:0] o;
  always @(posedge clk) begin
    if (!reset_n) st <= 2'd0;
    else
      case (st)
        2'd0: case (ctl) 1'd0: st <= 2'd0; 1'd1: st <= 2'd2; endcase
        2'd1: case (ctl) 1'd0: st <= 2'd2; 1'd1: st <= 2'd0; endcase
        2'd2: case (ctl) 1'd0: st <= 2'd0; 1'd1: st <= 2'd1; endcase
        default: st <= 2'd0;
      endcase
  end
  always @* begin
    case (st)
      2'd0: o = 1'd1;
      2'd1: o = 1'd1;
      2'd2: o = 1'd0;
      default: o = 1'd0;
    endcase
  end
  assign flags = o;
endmodule
